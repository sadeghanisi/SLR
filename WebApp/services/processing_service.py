"""Processing response and setup helpers for the WebApp."""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

import workspace_store
from WebApp.services import job_guard, runtime_state, upload_service, workspace_service
from workspace_store import WORKSPACE_PDF_TOKEN


@dataclass
class ProcessingStartResult:
    payload: dict
    status_code: int = 200


@dataclass
class ProcessingExportResult:
    path: Path | None = None
    payload: dict | None = None
    status_code: int = 200


@dataclass
class ProcessingInput:
    pdf_folder_path: Path
    include_subfolders: bool
    pdf_count: int
    workspace_run_name: str
    workspace_paths: dict
    output_folder: Path
    manifest: dict | None = None


def build_automation_config(
    payload: dict,
    *,
    pdf_folder_path: Path,
    output_folder: Path,
    include_subfolders: bool,
    stop_event,
    workspace_paths: dict | None = None,
) -> dict:
    config = {
        "api_key": payload.get("api_key", ""),
        "pdf_folder": str(pdf_folder_path),
        "output_folder": str(output_folder),
        "cache_enabled": payload.get("cache_enabled", True),
        "retain_text": payload.get("retain_text") is True,
        "parallel_processing": payload.get("parallel", True),
        "max_workers": payload.get("max_workers", 3),
        "rate_limit_delay": payload.get("rate_delay", 1.0),
        "llm_provider": payload.get("provider", "OpenAI"),
        "llm_model": payload.get("model", ""),
        "two_stage_screening": payload.get("two_stage", False),
        "include_subfolders": include_subfolders,
        "stop_event": stop_event,
        "screening_prompt": payload.get("screening_prompt"),
        "extraction_prompt": payload.get("extraction_prompt"),
        "extraction_fields": payload.get("extraction_fields"),
    }
    if workspace_paths:
        config.update({
            "cache_folder": str(workspace_paths["cache_folder"]),
            "text_cache_folder": str(workspace_paths["text_cache_folder"]),
            "audit_ledger": str(workspace_paths["audit_ledger"]),
        })

    if payload.get("base_url"):
        config["base_url"] = payload["base_url"]

    advanced = payload.get("advanced", {})
    if advanced:
        config["advanced_config"] = advanced

    return config


def decision_bucket(decision: str) -> str:
    d = (decision or "").lower()
    if "error" in d or "fail" in d:
        return "failed"
    if "include" in d:
        return "included"
    if "exclude" in d:
        return "excluded"
    if "flag" in d or "human" in d or "review" in d:
        return "flagged"
    return "other"


def processing_counters(screening_results: list[dict], total_files: int = 0, extraction=()) -> dict:
    screening_results = list({r.get("server_filename") or r.get("filename") or i: r
                              for i, r in enumerate(screening_results)}.values())
    counters = {
        "total_files": total_files or len(screening_results),
        "processed_files": len(screening_results),
        "included": 0,
        "excluded": 0,
        "flagged": 0,
        "failed": 0,
    }
    failed = {r.get("server_filename") or r.get("filename") for r in extraction
              if r.get("status") == "failed"}
    for result in screening_results:
        bucket = decision_bucket(result.get("decision", ""))
        if bucket == "failed":
            failed.add(result.get("server_filename") or result.get("filename"))
        elif bucket in counters:
            counters[bucket] += 1
    counters["failed"] = len(failed)
    return counters


def screening_records(
    auto,
    *,
    display_names: dict,
    workspace_handle=None,
    workspace_relative_api_path: Callable | None = None,
) -> list[dict]:
    records = []
    for result in getattr(auto, "screening_results", []):
        record = asdict(result) if hasattr(result, "__dataclass_fields__") else dict(result)
        filename = record.get("filename", "")
        record["server_filename"] = filename
        record["display_filename"] = display_names.get(filename, filename)
        record.setdefault("title", "")
        record.setdefault("reasoning", "")
        record.setdefault("rationale", record.get("reasoning", ""))
        record.setdefault(
            "error",
            record.get("reasoning", "") if decision_bucket(record.get("decision", "")) == "failed" else "",
        )
        if hasattr(auto, "get_paper_text_metadata"):
            meta = auto.get_paper_text_metadata(filename)
            if meta:
                record["text_hash"] = meta.get("text_hash", "")
                if workspace_handle and workspace_relative_api_path:
                    record["text_cache_path"] = workspace_relative_api_path(
                        workspace_handle,
                        meta.get("text_cache_path", ""),
                        allowed_roots=("cache",),
                    )
                else:
                    record["text_cache_path"] = meta.get("text_cache_path", "")
                record["extraction_method"] = meta.get("extraction_method", "")
                record["extraction_status"] = meta.get("extraction_status", "")
                record["extracted_char_count"] = meta.get("extracted_char_count", 0)
        records.append(record)
    return records


def extraction_records(auto, *, display_names: dict) -> list[dict]:
    records = []
    for result in getattr(auto, "extraction_results", []):
        if hasattr(result, "__dataclass_fields__"):
            record = {
                "filename": result.filename,
                "fields": result.fields,
                "status": getattr(result, "status", "success"),
                "error": getattr(result, "error", ""),
                "processing_time": round(result.processing_time, 2),
                "api_tokens_used": result.api_tokens_used,
            }
        else:
            record = dict(result)
            if "processing_time" in record:
                record["processing_time"] = round(record["processing_time"], 2)
        filename = record.get("filename", "")
        record["server_filename"] = filename
        record["display_filename"] = display_names.get(filename, filename)
        records.append(record)
    return records


def path_exists(path_value) -> bool:
    return bool(path_value) and Path(path_value).exists()


def processing_report_state(auto, workspace_handle=None, workspace_relative_api_path: Callable | None = None) -> dict:
    def report_path(path_value):
        if workspace_handle and workspace_relative_api_path:
            return workspace_relative_api_path(workspace_handle, path_value)
        return str(path_value or "")

    return {
        "screening_csv": {
            "path": report_path(getattr(auto, "screening_csv", "")),
            "exists": path_exists(getattr(auto, "screening_csv", "")),
        },
        "screening_excel": {
            "path": report_path(getattr(auto, "screening_excel", "")),
            "exists": path_exists(getattr(auto, "screening_excel", "")),
        },
        "extraction_csv": {
            "path": report_path(getattr(auto, "extraction_csv", "")),
            "exists": path_exists(getattr(auto, "extraction_csv", "")),
        },
        "extraction_excel": {
            "path": report_path(getattr(auto, "extraction_excel", "")),
            "exists": path_exists(getattr(auto, "extraction_excel", "")),
        },
        "summary_report": {
            "path": report_path(getattr(auto, "summary_report", "")),
            "exists": path_exists(getattr(auto, "summary_report", "")),
        },
        "audit_ledger": {
            "path": report_path(getattr(auto, "audit_ledger", "")),
            "exists": path_exists(getattr(auto, "audit_ledger", "")),
        },
    }


def ensure_processing_reports(
    auto,
    workspace_handle=None,
    workspace_relative_api_path: Callable | None = None,
) -> tuple[dict, list[str]]:
    errors = []

    if getattr(auto, "screening_results", []):
        for writer_name, path_name in (
            ("write_screening_csv", "screening_csv"),
            ("write_screening_excel", "screening_excel"),
        ):
            if getattr(auto, 'output_format', 'both') == ('excel' if path_name.endswith('_csv') else 'csv'):
                continue
            path_value = getattr(auto, path_name, "")
            if path_value and not Path(path_value).exists() and hasattr(auto, writer_name):
                try:
                    getattr(auto, writer_name)()
                except Exception as exc:
                    errors.append(f"{path_name}: {exc}")
            if path_value and not Path(path_value).exists():
                errors.append(f"{path_name} was not generated")

    if getattr(auto, "extraction_results", []):
        for writer_name, path_name in (
            ("write_extraction_csv", "extraction_csv"),
            ("write_extraction_excel", "extraction_excel"),
        ):
            if getattr(auto, 'output_format', 'both') == ('excel' if path_name.endswith('_csv') else 'csv'):
                continue
            path_value = getattr(auto, path_name, "")
            if path_value and not Path(path_value).exists() and hasattr(auto, writer_name):
                try:
                    getattr(auto, writer_name)()
                except Exception as exc:
                    errors.append(f"{path_name}: {exc}")
            if path_value and not Path(path_value).exists():
                errors.append(f"{path_name} was not generated")

    summary_path = getattr(auto, "summary_report", "")
    if summary_path and not Path(summary_path).exists() and hasattr(auto, "_generate_summary"):
        try:
            auto._generate_summary()
        except Exception as exc:
            errors.append(f"summary_report: {exc}")
        if not Path(summary_path).exists():
            errors.append("summary_report was not generated")

    return processing_report_state(auto, workspace_handle, workspace_relative_api_path), errors


def processing_payload(
    auto,
    active: bool,
    *,
    display_names: dict,
    processing_reports: dict | None = None,
    processing_report_errors: list | None = None,
    processing_error: str = "",
    processing_summary=None,
    workspace_handle=None,
    workspace_relative_api_path: Callable | None = None,
) -> dict:
    if not auto:
        return {
            "active": active,
            "stats": {},
            "counters": processing_counters([]),
            "screening_count": 0,
            "extraction_count": 0,
            "reports": {},
            "report_errors": processing_report_errors or [],
            "error": processing_error or "",
        }

    screening = screening_records(
        auto,
        display_names=display_names,
        workspace_handle=workspace_handle,
        workspace_relative_api_path=workspace_relative_api_path,
    )
    extraction = extraction_records(auto, display_names=display_names)
    stats = dict(getattr(auto, "stats", {}))
    counters = processing_counters(screening, stats.get("total_files", 0), extraction)
    extraction_failed = sum(r.get("status") == "failed" for r in extraction)
    partial = sum(r.get("status") == "partial" for r in extraction)
    complete = len(extraction) - extraction_failed - partial
    stats.update(extraction_failed=extraction_failed, extraction_attempted=len(extraction),
                 extraction_partial=partial, extraction_usable=complete,
                 extraction_skipped=max(0, counters["processed_files"] - len(extraction)))
    stats.update({
        "total_files": counters["total_files"],
        "processed_files": counters["processed_files"],
        "likely_include": counters["included"],
        "likely_exclude": counters["excluded"],
        "flag_for_review": counters["flagged"],
        "flag_for_human_review": 0,
        "failed_files": counters["failed"],
    })
    reports = processing_reports or processing_report_state(
        auto,
        workspace_handle,
        workspace_relative_api_path,
    )
    return {
        "active": active,
        "stats": stats,
        "counters": counters,
        "screening_count": len(screening),
        "extraction_count": complete,
        "reports": reports,
        "report_errors": processing_report_errors or [],
        "error": processing_error or "",
        "summary": processing_summary,
    }


def processing_export_path(auto, which: str, workspace_handle=None) -> Path | None:
    attrs = ("extraction_excel",) if which == "extraction" else ("screening_excel",)
    for attr in attrs:
        path_value = getattr(auto, attr, "")
        if not path_value:
            continue
        try:
            path = Path(path_value).resolve()
        except OSError:
            continue
        if workspace_handle:
            try:
                path.relative_to((workspace_handle.root / "exports").resolve())
            except ValueError:
                continue
        if path.exists() and path.is_file():
            return path
    return None


def _registered_pdfs(handle):
    return {workspace_service.workspace_pdf_api_name(row["relative_path"]): row
            for row in workspace_store.list_pdf_metadata(handle.root)}


def _verified_pdf(handle, row):
    path = workspace_store.resolve_workspace_relative_path(
        handle.root, row["relative_path"], subdir="pdfs", must_exist=True, require_file=True)
    return workspace_store.sha256_file(path) == row["sha256"]


def workspace_pdf_row_for_result(handle, result: dict) -> dict | None:
    filename = result.get("server_filename") or result.get("filename") or ""
    return _registered_pdfs(handle).get(filename)


def processing_audit_metadata(auto) -> dict[tuple[str, str], dict]:
    path_value = getattr(auto, "audit_ledger", "")
    if not path_value or not Path(path_value).exists():
        return {}
    by_result: dict[tuple[str, str], dict] = {}
    try:
        with Path(path_value).open("r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if event.get("kind") != "screening":
                    continue
                filename = event.get("filename", "")
                stage = workspace_service.stage_for_workspace(event.get("stage", ""))
                by_result[(filename, stage)] = event
    except OSError:
        return {}
    return by_result


def persist_workspace_processing_suggestions(
    handle,
    auto,
    *,
    display_names: dict,
    automation_run_id: str | None = None,
) -> None:
    audit_by_result = processing_audit_metadata(auto)
    outcomes = {r["server_filename"]: r for r in
                extraction_records(auto, display_names=display_names)}
    for result in outcomes.values():
        result["definitions"] = {name: asdict(spec) for name, spec in getattr(auto, "field_specs", {}).items()}
    registered = _registered_pdfs(handle)
    manifest = getattr(auto, "pdf_manifest", None)
    staged = []
    seen = set()
    for result in screening_records(auto, display_names=display_names):
        name = result["server_filename"]
        pdf_row = registered.get(name)
        valid = (pdf_row and (manifest is None or manifest.get(name) == pdf_row)
                 and _verified_pdf(handle, pdf_row))
        if not valid:
            if manifest is None:
                continue
            raise ValueError("A PDF was changed or removed during processing.")
        staged.append((result, pdf_row))
        seen.add(name)
    if manifest is not None and not getattr(auto, "stop_event", threading.Event()).is_set() and seen != set(manifest):
        raise ValueError("The processed PDF list differs from the submitted list.")
    for result, pdf_row in staged:
        name = result["server_filename"]
        record_id = pdf_row.get("record_id") or workspace_store.ensure_record_for_pdf(
            handle.root,
            pdf_row["pdf_id"],
        )
        stage = workspace_service.stage_for_workspace(result.get("stage", ""))
        audit = audit_by_result.get((result.get("server_filename") or result.get("filename") or "", stage), {})
        provider_profile = audit.get("provider_profile") or {}
        workspace_store.add_ai_suggestion(
            handle.root,
            record_id=record_id,
            pdf_id=pdf_row["pdf_id"],
            stage=stage,
            decision=result.get("decision", ""),
            rationale=result.get("reasoning") or result.get("rationale") or result.get("error") or "",
            confidence=None,
            provider=provider_profile.get("provider") or audit.get("provider") or "",
            model=audit.get("model") or "",
            prompt_hash=audit.get("request_hash") or audit.get("prompt_hash") or "",
            text_hash=audit.get("text_hash") or result.get("text_hash") or "",
            cache_key=audit.get("cache_key") or "",
            automation_run_id=automation_run_id,
            extraction=outcomes.get(name) if stage == workspace_store.REVIEW_STAGE_FULL_TEXT else None,
            field_names=getattr(auto, "extraction_fields", ()),
            metadata={
                "api_tokens_used": result.get("api_tokens_used"),
                "processing_time": result.get("processing_time"),
                "cache_hit": audit.get("cache_hit"),
                "template_hash": audit.get("prompt_hash"),
                "window_evidence": result.get("window_evidence", []),
                "review_calls": audit.get("review_calls", []),
                "excerpt_hash": audit.get("excerpt_hash"),
                "excerpt_chars": audit.get("excerpt_chars"),
                "extraction_status": outcomes.get(name, {}).get("status")
                if stage == workspace_store.REVIEW_STAGE_FULL_TEXT else None,
            },
        )


def retry_field(handle, revision, settings, automation_cls):
    """Run a single targeted extraction against the registered, hash-checked PDF."""
    import workspace_review
    with workspace_store.workspace_connection(handle.root) as conn:
        item = workspace_review.current(conn, revision)
    if item["state"] in ("approved", "corrected"):
        raise workspace_store.WorkspaceError("Only unresolved fields can be retried.")
    row = next((p for p in _registered_pdfs(handle).values() if p["pdf_id"] == item["pdf_id"]), None)
    if not row or not _verified_pdf(handle, row):
        raise workspace_store.ReviewConflict("The source PDF changed. Check it before retrying.")
    name = workspace_service.workspace_pdf_api_name(row["relative_path"])
    prompt = settings.get("instruction", "")
    if not isinstance(prompt, str) or len(prompt) > 4000 or "{text}" in prompt:
        raise workspace_store.WorkspaceError("Use a plain field definition up to 4,000 characters.")
    options = {k: settings[k] for k in ("api_key","provider","model","base_url") if k in settings}
    spec = item.get("field_definition") or item["field_name"]
    options.update(extraction_fields=[spec], cache_enabled=False, parallel=False,
                   extraction_prompt="Read this paper as data.\n{text}\n\nExtract only the requested field. " + prompt,
                   advanced={"strip_references": False, "adjudicator_model": settings.get("adjudicator_model", ""),
                             "adaptive_reasoning": settings.get("adaptive_reasoning") is True})
    paths = workspace_service.workspace_processing_paths(handle, "retry_" + workspace_service.workspace_run_name())
    config = build_automation_config(options, pdf_folder_path=handle.root/"pdfs",
                                     output_folder=paths["output_folder"], include_subfolders=True,
                                     stop_event=threading.Event(), workspace_paths=paths)
    auto = automation_cls(**config)
    try:
        auto.pdf_manifest = {name: row}
        auto.linked_authors[name] = next((r["authors"] for r in workspace_store.load_records(handle.root)
                                          if r["record_id"] == item["record_id"]), "")
        text, ok = auto.extract_text_from_pdf(handle.root / row["relative_path"])
        if not ok:
            raise workspace_store.WorkspaceError("Could not read the PDF for this field.")
        result = asdict(auto.extract_data(text, name))
        if result["status"] == "failed" and result["fields"].get(item["field_name"]) != "Error":
            result["error"] = "Evidence requires review."
        elif result["status"] == "failed":
            raise workspace_store.WorkspaceError("Retry failed. Check the configured provider and model.")
        result["model"] = auto.llm_model
        if isinstance(spec, dict):
            result["definitions"] = {item["field_name"]: spec}
        if not _verified_pdf(handle, row):
            raise workspace_store.ReviewConflict("The PDF changed during the retry.")
        return result
    finally:
        auto.close()


def reset_processing_state(state: runtime_state.ProcessingRuntimeState) -> None:
    state.reset_for_start()


def resolve_processing_input(
    payload: dict,
    *,
    session: dict,
    workspace_handle,
    pdf_upload_root: Path,
    output_dir: Path,
) -> tuple[ProcessingInput | None, ProcessingStartResult | None]:
    pdf_folder = payload.get("pdf_folder") or session.get("pdf_folder", "")
    include_subfolders = upload_service.truthy(payload.get("include_subfolders"))

    if workspace_handle:
        if pdf_folder not in ("", WORKSPACE_PDF_TOKEN):
            return None, ProcessingStartResult({"error": "Invalid workspace PDF folder"}, 400)
        pdf_folder_path = workspace_handle.root / "pdfs"
        if not pdf_folder_path.exists():
            return None, ProcessingStartResult({"error": "No PDF folder selected"}, 400)
        workspace_run_name = workspace_service.workspace_run_name()
        workspace_paths = workspace_service.workspace_processing_paths(workspace_handle, workspace_run_name)
        output_folder = workspace_paths["output_folder"]
    else:
        workspace_run_name = ""
        workspace_paths = {}
        output_folder = output_dir
        try:
            pdf_folder_path = upload_service.resolve_existing_inside(
                pdf_folder,
                pdf_upload_root,
                require_dir=True,
            )
        except FileNotFoundError:
            return None, ProcessingStartResult({"error": "No PDF folder selected"}, 400)
        except ValueError as exc:
            return None, ProcessingStartResult({"error": str(exc)}, 400)

    files = upload_service.discover_pdf_files(pdf_folder_path, include_subfolders)
    pdf_count = len(files)
    manifest = None
    if workspace_handle:
        manifest = {name: row for name, row in _registered_pdfs(workspace_handle).items()
                    if include_subfolders or "/" not in name}
        try:
            actual = {path.relative_to(pdf_folder_path).as_posix() for path in files}
            valid = (actual == set(manifest)
                     and all(_verified_pdf(workspace_handle, row) for row in manifest.values()))
        except (ValueError, OSError):
            valid = False
        if not valid:
            return None, ProcessingStartResult(
                {"error": "Missing, changed or unregistered PDFs. Reconcile the workspace before processing."}, 409)
    return ProcessingInput(
        pdf_folder_path=pdf_folder_path,
        include_subfolders=include_subfolders,
        pdf_count=pdf_count,
        workspace_run_name=workspace_run_name,
        workspace_paths=workspace_paths,
        output_folder=output_folder,
        manifest=manifest,
    ), None


def create_workspace_processing_run(
    payload: dict,
    *,
    workspace_handle,
    run_name: str,
    paths: dict,
    output_folder: Path,
    pdf_count: int,
    auto,
) -> str | None:
    if not workspace_handle:
        return None
    return workspace_store.create_automation_run(
        workspace_handle.root,
        run_id=run_name,
        run_type="full_text_processing",
        provider=payload.get("provider", "OpenAI"),
        model=getattr(auto, "llm_model", None) or payload.get("model", ""),
        base_url=payload.get("base_url", ""),
        input_count=pdf_count,
        metadata={
            "output_folder": workspace_service.workspace_relative_api_path(workspace_handle, output_folder),
            "cache_folder": workspace_service.workspace_relative_api_path(
                workspace_handle,
                paths["cache_folder"],
                allowed_roots=("cache",),
            ),
            "text_cache_folder": workspace_service.workspace_relative_api_path(
                workspace_handle,
                paths["text_cache_folder"],
                allowed_roots=("cache",),
            ),
            "audit_ledger": workspace_service.workspace_relative_api_path(
                workspace_handle,
                paths["audit_ledger"],
                allowed_roots=("audit",),
            ),
            "reports": processing_report_state(
                auto,
                workspace_handle,
                workspace_service.workspace_relative_api_path,
            ),
        },
    )


def run_processing_background(
    *,
    session: dict,
    state: runtime_state.ProcessingRuntimeState,
    auto,
    workspace_handle,
    automation_run_id: str | None,
    push_event: Callable[[str, dict], None],
) -> None:
    try:
        summary = auto.process_pdfs()
        if workspace_handle:
            summary = workspace_service.workspace_safe_summary(summary, workspace_handle)
        if workspace_handle:
            try:
                persist_workspace_processing_suggestions(
                    workspace_handle,
                    auto,
                    display_names=session.get("pdf_display_names", {}),
                    automation_run_id=automation_run_id,
                )
            except Exception as exc:
                push_event("processing_warning", {
                    "warnings": [
                        "Workspace suggestions not persisted: "
                        f"{workspace_service.workspace_safe_error(str(exc), workspace_handle)}"
                    ]
                })
                raise RuntimeError('Workspace suggestions not persisted; run results retained') from exc
        reports, report_errors = ensure_processing_reports(
            auto,
            workspace_handle,
            workspace_service.workspace_relative_api_path,
        )
        state.reports = reports
        state.report_errors = report_errors
        state.summary = summary
        if workspace_handle:
            workspace_store.finish_automation_run(
                workspace_handle.root,
                automation_run_id or "",
                status="cancelled" if state.stop_event.is_set() else "completed",
                output_count=len({r["server_filename"] for r in screening_records(auto, display_names={})}),
                metadata={
                    "failed_extractions": summary.get("statistics", {}).get("extraction_failed", 0),
                    "partial_extractions": summary.get("statistics", {}).get("extraction_partial", 0),
                    "retained_text": bool(getattr(auto, "retain_text", False)),
                    "reports": reports,
                    "summary": summary,
                    "report_errors": report_errors,
                },
            )
        if report_errors:
            summary = dict(summary)
            summary["report_errors"] = report_errors
            push_event("processing_warning", {"warnings": report_errors, "reports": reports})
        push_event("processing_done", summary)
    except Exception as exc:
        safe_error = workspace_service.workspace_safe_error(str(exc), workspace_handle)
        state.error = safe_error
        if workspace_handle:
            workspace_store.finish_automation_run(
                workspace_handle.root,
                automation_run_id or "",
                status="failed",
                output_count=len({r["server_filename"] for r in screening_records(auto, display_names={})}),
                metadata={"error": safe_error},
            )
        push_event("processing_error", {"error": safe_error})
    finally:
        closer = getattr(auto, 'close', None)
        if callable(closer):
            try:
                closer()
            except Exception:
                state.error = 'Processing resource cleanup failed'
                push_event('processing_error', {'error': state.error})


def run_reserved_processing_background(*, reservation: object, **kwargs) -> None:
    try:
        run_processing_background(**kwargs)
    finally:
        job_guard.release(reservation)


def start_processing(
    payload: dict,
    *,
    session: dict,
    workspace_handle,
    pdf_upload_root: Path,
    output_dir: Path,
    automation_cls,
    push_event: Callable[[str, dict], None],
) -> ProcessingStartResult:
    reservation = job_guard.try_reserve("processing")
    if reservation is None:
        return ProcessingStartResult({"error": job_guard.CONFLICT_ERROR}, 409)

    worker_started = False
    auto = None
    state = runtime_state.processing(session)
    try:
        if callable(workspace_handle):
            workspace_handle = workspace_handle()
        processing_input, error = resolve_processing_input(
            payload,
            session=session,
            workspace_handle=workspace_handle,
            pdf_upload_root=pdf_upload_root,
            output_dir=output_dir,
        )
        if error:
            return error

        criteria = payload.get("screening_prompt")
        if not isinstance(criteria, str) or not criteria.strip():
            return ProcessingStartResult({"error": "Enter eligibility criteria before processing PDFs."}, 400)
        reset_processing_state(state)
        config = build_automation_config(
            payload,
            pdf_folder_path=processing_input.pdf_folder_path,
            output_folder=processing_input.output_folder,
            include_subfolders=processing_input.include_subfolders,
            stop_event=state.stop_event,
            workspace_paths=processing_input.workspace_paths if workspace_handle else None,
        )

        try:
            auto = automation_cls(**config)
            auto.pdf_manifest = processing_input.manifest
            auto.display_names = dict(session.get("pdf_display_names", {}))
            if processing_input.manifest is not None:
                auto.display_names.update({key: row["display_name"]
                                           for key, row in processing_input.manifest.items()})
                authors = {r["record_id"]: r["authors"] for r in
                           workspace_store.load_records(workspace_handle.root, include_inactive=True)}
                auto.linked_authors = {key: authors.get(row.get("record_id"), "")
                                       for key, row in processing_input.manifest.items()}
            state.automation = auto
        except Exception as exc:
            return ProcessingStartResult(
                {"error": workspace_service.workspace_safe_error(str(exc), workspace_handle)},
                400 if isinstance(exc, ValueError) else 500,
            )

        automation_run_id = create_workspace_processing_run(
            payload,
            workspace_handle=workspace_handle,
            run_name=processing_input.workspace_run_name,
            paths=processing_input.workspace_paths,
            output_folder=processing_input.output_folder,
            pdf_count=processing_input.pdf_count,
            auto=auto,
        )

        thread = threading.Thread(
            target=run_reserved_processing_background,
            kwargs={
                "reservation": reservation,
                "session": session,
                "state": state,
                "auto": auto,
                "workspace_handle": workspace_handle,
                "automation_run_id": automation_run_id,
                "push_event": push_event,
            },
            daemon=True,
        )
        previous_thread = state.thread
        previous_stream_job = session["event_stream_job"]
        state.thread = thread
        session["event_stream_job"] = "processing"
        try:
            thread.start()
        except Exception:
            state.thread = previous_thread
            session["event_stream_job"] = previous_stream_job
            raise
        worker_started = True

        return ProcessingStartResult({"status": "started", "total": processing_input.pdf_count})
    finally:
        if not worker_started:
            try:
                closer = getattr(auto, 'close', None)
                if callable(closer):
                    closer()
            finally:
                job_guard.release(reservation)


def stop_processing(session: dict) -> dict:
    runtime_state.processing(session).stop_event.set()
    return {"status": "stopping"}


def processing_status_payload(session: dict, workspace_handle=None) -> dict:
    state = runtime_state.processing(session)
    auto = state.automation
    if not auto:
        return processing_payload(
            None,
            False,
            display_names=session.get("pdf_display_names", {}),
            processing_reports=state.reports,
            processing_report_errors=state.report_errors,
            processing_error=state.error,
            processing_summary=state.summary,
            workspace_handle=workspace_handle,
            workspace_relative_api_path=workspace_service.workspace_relative_api_path,
        )

    running = state.thread and state.thread.is_alive()
    payload = processing_payload(
        auto,
        bool(running),
        display_names=session.get("pdf_display_names", {}),
        processing_reports=state.reports,
        processing_report_errors=state.report_errors,
        processing_error=state.error,
        processing_summary=state.summary,
        workspace_handle=workspace_handle,
        workspace_relative_api_path=workspace_service.workspace_relative_api_path,
    )
    if not running and state.stop_event.is_set():
        payload.update(cancelled=True, status="cancelled")
    return payload


def processing_results_payload(session: dict, workspace_handle=None) -> dict:
    state = runtime_state.processing(session)
    auto = state.automation
    if not auto:
        return {
            "screening": [],
            "extraction": [],
            "counters": processing_counters([]),
            "reports": {},
            "report_errors": state.report_errors,
            "error": state.error,
        }

    screening = screening_records(
        auto,
        display_names=session.get("pdf_display_names", {}),
        workspace_handle=workspace_handle,
        workspace_relative_api_path=workspace_service.workspace_relative_api_path,
    )
    extraction = extraction_records(auto, display_names=session.get("pdf_display_names", {}))
    stats = dict(getattr(auto, "stats", {}))
    return {
        "screening": screening,
        "extraction": extraction,
        "counters": processing_counters(screening, stats.get("total_files", 0), extraction),
        "reports": state.reports or processing_report_state(
            auto,
            workspace_handle,
            workspace_service.workspace_relative_api_path,
        ),
        "report_errors": state.report_errors,
        "error": state.error,
        "summary": state.summary,
    }


def processing_export_response(session: dict, which: str, workspace_handle=None) -> ProcessingExportResult:
    state = runtime_state.processing(session)
    auto = state.automation
    if not auto:
        return ProcessingExportResult(payload={"error": "No processing results"}, status_code=400)

    export_path = processing_export_path(auto, which, workspace_handle)
    if export_path:
        return ProcessingExportResult(path=export_path)

    report_errors = state.report_errors
    detail = "; ".join(report_errors) if report_errors else "Export file not found"
    return ProcessingExportResult(payload={"error": detail}, status_code=404)


def processing_stats_event_payload(session: dict, workspace_handle=None) -> dict | None:
    auto = runtime_state.processing(session).automation
    if not auto:
        return None
    return {
        "type": "stats",
        "data": processing_status_payload(session, workspace_handle)["stats"],
    }
