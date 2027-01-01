"""Offline integration checks for the corrective audit changes."""
import hashlib
import io
import json
from types import SimpleNamespace

import pytest

import housing_enhanced as engine
import llm_interface as llm
import workspace_store as store
import WebApp.app as web
from WebApp.services import runtime_state, response_builders
from scripts.sync_version import sync_text


class Model:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.requests = []
        self.provider = SimpleNamespace(model="resolved-model")

    def chat_completion_with_tokens(self, messages, **kwargs):
        self.requests.append(messages)
        return json.dumps(next(self.replies)), 3

    def chat_completion_structured(self, *args, **kwargs):
        return None, 0


@pytest.fixture
def project(tmp_path, monkeypatch):
    for key in ("REFERENCE_UPLOAD_DIR", "PDF_UPLOAD_ROOT", "OUTPUT_DIR"):
        folder = tmp_path / key
        folder.mkdir()
        monkeypatch.setattr(web, key, folder)
    monkeypatch.setattr(web, "SETTINGS_FILE", tmp_path / "settings.json")
    session = {}
    runtime_state.initialize(session)
    monkeypatch.setattr(web, "session", session)
    monkeypatch.setitem(web.app.config, "TESTING", True)
    client = web.app.test_client()
    root = tmp_path / "project"
    response = client.post("/api/workspaces/create", json={"path": str(root), "reviewer_name": "River"})
    assert response.status_code == 200
    return client, root


def ingest(client, rows):
    data = ("title,authors,year,doi,abstract\n" + rows).encode()
    upload = client.post("/api/references/upload", data={"file": (io.BytesIO(data), "paper.csv")})
    result = client.post("/api/references/parse", json={"path": upload.json["path"]})
    assert result.status_code == 200
    return result.json


def test_source_rows_and_manual_duplicate_restoration(project):
    client, root = project
    rows = ingest(client, "Trial,A,2024,10.1/a,Study\nOther,B,2023,doi:10.1/A,Alternate\n,B,2025,,No title\n")
    assert (rows["input_count"], rows["count"], rows["skipped_count"]) == (3, 2, 1)
    assert rows["skipped"] == [{"row": 3, "reason": "Missing title"}]
    client.post("/api/references/deduplicate", json={})
    counts = store.get_prisma_ready_counts(root)["counts"]
    assert counts["raw_imported_reference_rows"]["value"] == 3
    assert counts["skipped_reference_rows"]["value"] == 1
    hidden, = client.get("/api/references/duplicates").json["items"]
    restored = client.post("/api/references/restore", json={"record_id": hidden["record_id"]})
    assert restored.status_code == 200
    assert len(store.get_review_queue(root)) == 2
    assert client.post("/api/references/deduplicate", json={}).json["remaining"] == 2


def test_abstract_run_links_reviewer_evidence_and_revision(project, monkeypatch):
    client, root = project
    ingest(client, "Trial,A,2024,,An abstract with 12 people\n")
    model = Model({"decision": "Include", "rationale": "eligible", "confidence": "High"})
    monkeypatch.setattr(web, "LLMManager", lambda *args, **kwargs: model)
    result = client.post("/api/screening/start", json={"provider": "Test", "criteria": "Adults", "rate_delay": 0})
    assert result.status_code == 200
    runtime_state.screening(web.session).thread.join(5)
    item, = store.get_review_queue(root)
    assert item["abstract"] == "An abstract with 12 people"
    suggestion = item["latest_ai_suggestion"]
    assert suggestion["model"] == "resolved-model"
    assert suggestion["prompt_hash"] == hashlib.sha256(json.dumps(
        model.requests[0], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    run, = store.get_export_metadata(root)["automation_runs"]
    assert run["run_id"] == suggestion["automation_run_id"]
    assert run["status"] == "completed" and run["output_count"] == 1
    assert "Adults" not in json.dumps(run)
    body = {"review_item_id": item["item_id"], "decision_id": suggestion["decision_id"], "human_decision_id": ""}
    assert client.post("/api/workspace/review/accept-ai", json=body).status_code == 200
    assert client.post("/api/workspace/review/accept-ai", json=body).status_code == 409
    row, = store.get_decision_export_rows(root, actor_type="human")
    assert row["accepted_ai_decision_id"] == suggestion["decision_id"]
    assert row["reviewer_name"] == "River"


def test_workspace_header_rejects_previous_tab(project):
    client, root = project
    old_id = web.session["workspace"].workspace_id
    client.post("/api/workspaces/create", json={"path": str(root.parent / "new")})
    stale = client.post("/api/references/upload", headers={"X-SLR-Workspace": old_id},
                        data={"file": (io.BytesIO(b"title\nTitle\n"), "file.csv")})
    assert stale.status_code == 409
    assert not web.session["reference_uploads"]


def test_queue_pagination_and_bounded_queries(project, monkeypatch):
    client, root = project
    ingest(client, "".join(f"Article {i:04d},A,2024,,Text\n" for i in range(1000)))
    ids = set()
    for offset in (0, 50):
        page = client.get(f"/api/workspace/review/queue?offset={offset}&limit=50").json
        assert page["total"] == 1000 and len(page["items"]) == 50
        ids.update(item["item_id"] for item in page["items"])
    assert len(ids) == 100
    connect = store.connect
    statements = []

    def traced(path):
        connection = connect(path)
        connection.set_trace_callback(statements.append)
        return connection

    monkeypatch.setattr(store, "connect", traced)
    payload = response_builders.workspace_review_queue_response(web.session["workspace"])
    reads = sum(sql.strip().upper().startswith("SELECT") for sql in statements)
    print(f"Queue of {len(payload['items'])} items, {reads} SELECT statements")
    assert reads < 60
    assert len(payload["items"]) == 1000


@pytest.mark.parametrize("retain", [False, True])
def test_registered_pdf_pipeline_and_retention(project, monkeypatch, retain):
    import pymupdf
    from openpyxl import load_workbook

    client, root = project
    record = ingest(client, "Trial,A,2024,,Abstract\n")["sample"][0]
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((40, 75), "Trial enrolled 12 adults.")
        data = doc.tobytes()
    upload = client.post("/api/pdfs/upload", data={
        "files": (io.BytesIO(data), "trial.pdf"), "record_id": record["record_id"],
    })
    assert upload.status_code == 200
    listed, = client.get("/api/pdfs/list").json["files"]
    assert listed["record_id"] == record["record_id"]
    model = Model({"decision": "Flag for Human Review", "reasoning": "Check the methods"},
                  {"decision": "Likely Include", "reasoning": "Eligible"},
                  {"population": "12", "population_quote": "12 adults"})
    monkeypatch.setattr(engine.SystematicReviewAutomation, "_init_llm", lambda self: model)
    response = client.post("/api/processing/start", json={
        "provider": "OpenAI", "screening_prompt": "Include trials with at least ten participants",
        "extraction_fields": ["population"], "two_stage": True, "cache_enabled": False,
        "retain_text": retain, "parallel": False,
    })
    assert response.status_code == 200, response.json
    state = runtime_state.processing(web.session)
    state.thread.join(30)
    assert not state.thread.is_alive() and not state.error, state.error
    assert len(model.requests) == 3
    assert all(messages[-1]["content"].count("12 adults") == 1 for messages in model.requests)
    results = client.get("/api/processing/results").json
    assert results["counters"]["processed_files"] == 1
    assert results["summary"]["screened_count"] == 1
    assert results["summary"]["extracted_count"] == 1
    assert results["summary"]["statistics"]["first_pass_flags"] == 1
    assert len(results["screening"]) == 2
    assert results["screening"][0]["extraction_method"] == "pymupdf4llm"
    assert len(store.load_records(root)) == 1
    assert len([r for r in store.get_review_queue(root) if r["pdf_id"] == listed["pdf_id"]]) == 2
    run, = store.get_export_metadata(root)["automation_runs"]
    assert run["input_count"] == run["output_count"] == 1
    workbook = load_workbook(state.automation.extraction_excel, read_only=True)
    try:
        headers, values = list(workbook.active.values)
        row = dict(zip(headers, values, strict=True))
        assert row["Filename"] == listed["name"]
        assert row["Display Filename"] == "trial.pdf"
        assert row["Population Quote"] == "12 adults"
    finally:
        workbook.close()
    cached = root / "cache" / "text_cache"
    assert len(list(cached.glob("*.txt"))) == int(retain)
    if retain:
        other = cached / "user.txt"
        other.write_text("unrelated", encoding="utf-8")
        assert client.post("/api/workspace/text-cache/clear", json={"confirm": True}).json == {"count": 1}
        assert list(cached.glob("*.txt")) == [other]
        assert (root / "pdfs" / listed["name"]).exists()


def test_processing_requires_explicit_criteria(project):
    client, _ = project
    for criteria in (None, "", "   "):
        response = client.post("/api/processing/start", json={"screening_prompt": criteria})
        assert response.status_code == 400 and "criteria" in response.json["error"]


def test_local_profiles_enforce_destination_and_schema():
    for name in ("LM Studio", "Ollama (Local)"):
        with pytest.raises(ValueError, match="loopback"):
            llm.LLMManager(name, "dummy", "", base_url="https://external.invalid/v1")
    for fields in (["filename"], ["A-B", "A B"], ["sample", "sample_quote"], ["api_tokens_used"]):
        with pytest.raises(ValueError):
            engine.validate_extraction_fields(fields)
    with pytest.raises(ValueError):
        engine._render_paper_prompt("Screen {text} {text}", "paper")


def test_rate_limits_track_active_managers():
    llm.reset_rate_limiters_for_tests()
    with llm.LLMManager("Ollama (Local)", "", "") as low:
        with llm.LLMManager("Ollama (Local)", "", "",
                            rate_limit_config={"min_interval": 4, "max_concurrency": 1}) as high:
            assert low.rate_limiter is high.rate_limiter
            assert low.rate_limiter.min_interval == 4
            assert low.rate_limiter.max_concurrency == 1
        assert low.rate_limiter.min_interval == low.rate_limit_min_interval
        assert low.rate_limiter.max_concurrency == low.rate_limit_max_concurrency
    llm.reset_rate_limiters_for_tests()


def test_release_sync_preserves_dependency_versions():
    source = "cff-version: 1.2.0\nversion: 3.5.3\nRequires Python 3.12.1 and flask 3.1.0\n"
    assert sync_text(source, "4.0.0") == source.replace("version: 3.5.3", "version: 4.0.0")


def test_review_one_field_retry_history_export_and_reopen(project, monkeypatch):
    import csv
    import pymupdf
    client, root = project
    record = ingest(client, "Article,A,2025,,Cohort study\n")["sample"][0]
    with pymupdf.open() as doc:
        doc.new_page().insert_text((40, 75), "Introduction.")
        doc.new_page().insert_text((40, 75), "The cohort enrolled 12 adults.")
        payload = doc.tobytes()
    upload = client.post("/api/pdfs/upload", data={
        "files": (io.BytesIO(payload), "trial.pdf"), "record_id": record["record_id"],
    })
    assert upload.status_code == 200
    pdf, = client.get("/api/pdfs/list").json["files"]
    suggestion = dict(record_id=record["record_id"], pdf_id=pdf["pdf_id"], stage="full_text",
                      decision="Likely Include", field_names=["count"],
                      extraction={"fields": {}, "status": "partial", "error": "unresolved"})
    store.add_ai_suggestion(root, **suggestion)
    url = "/api/workspace/fields"
    item, = client.get(url).json["items"]
    old = item["revision"]
    assert client.post(url, json=dict(revision=old, action="approve")).status_code == 400
    model = Model(dict(count="12", count_quote="12 adults"))
    monkeypatch.setattr(engine.SystematicReviewAutomation, "_init_llm", lambda self: model)
    resp = client.post(url, json=dict(revision=old, action="retry", provider="OpenAI", model="demo"))
    assert resp.status_code == 200, resp.json
    row = resp.json["item"]
    assert row["state"] == "pending" and row["value"] == "12" and row["page"] == "2"
    assert len(model.requests) == 1
    assert client.post(url, json=dict(revision=old, action="reject")).status_code == 409
    approved = client.post(url, json=dict(revision=row["revision"], action="approve")).json["item"]
    assert approved["approved_value"] == "12"
    assert client.post(url, json=dict(revision=approved["revision"], action="retry")).status_code == 400
    corrected = client.post(url, json=dict(revision=approved["revision"], action="correct",
                                           value="11", note="See subgroup on p. 2")).json["item"]
    assert corrected["approved_value"] == "11" and not corrected.get("quote")
    client.post("/api/workspaces/close", json={})
    assert client.post("/api/workspaces/open", json=dict(path=str(root))).status_code == 200
    assert client.get(url).json["items"][0]["revision"] == corrected["revision"]
    history = client.get(url + "?revision=" + corrected["revision"]).json["history"]
    assert [x["state"] for x in history] == ["corrected","approved","pending","pending"]
    folder = client.post("/api/workspace/exports/generate", json={}).json["export"]["folder"]
    with (root/folder/"workspace_extraction_fields.csv").open(encoding="utf8") as stream:
        assert next(csv.DictReader(stream))["approved_value"] == "11"
    rejected = client.post(url, json=dict(action="reject", revision=corrected["revision"])).json["item"]
    assert rejected["state"] == "rejected" and not rejected["approved_value"]
    store.add_ai_suggestion(root, **suggestion)
    assert client.post(url, json=dict(action="reject", revision=rejected["revision"])).status_code == 409
    assert client.get(url).json["items"][0]["state"] == "pending"
    (root/"pdfs"/pdf["name"]).write_bytes(b"changed")
    fresh = client.get(url).json["items"][0]
    assert client.post(url, json=dict(action="retry", revision=fresh["revision"])).status_code == 409


def test_version_links_persist_and_keep_separate_reports(project):
    client, root = project
    rows = ("title,authors,year,journal,doi\n"
            "A model of planetary motion,Ana Ortiz,2022,arXiv,10.48550/arxiv.2201.01234\n"
            "A model of planetary motion,Ana Ortiz,2023,Journal,10.1/example\n")
    upload = client.post("/api/references/upload", data={"file": (io.BytesIO(rows.encode()), "papers.csv")})
    assert client.post("/api/references/parse", json={"path": upload.json["path"]}).status_code == 200
    assert client.post("/api/references/deduplicate", json={}).json["remaining"] == 2
    url = "/api/workspace/study-links"
    row, = client.get(url).json["items"]
    assert row["state"] == "suggested"
    assert client.post(url, json=dict(revision=row["revision"], state="confirmed")).status_code == 200
    assert client.post(url, json=dict(revision=row["revision"], state="dismissed")).status_code == 409
    assert client.post("/api/references/deduplicate", json={}).json["remaining"] == 2
    updated, = client.get(url).json["items"]
    assert updated["state"] == "confirmed"
    folder = client.post("/api/workspace/exports/generate", json={}).json["export"]["folder"]
    assert "confirmed" in (root/folder/"workspace_study_links.csv").read_text(encoding="utf8")
    assert client.post(url, json=dict(revision=updated["revision"], state="dismissed")).status_code == 200
    assert len(store.load_records(root)) == 2


def test_multiple_reports_get_their_own_evidence_and_status(project):
    from WebApp.services import processing_service as service
    client, root = project
    for name in ("one", "two", "three"):
        path = root/"pdfs"/(name+".pdf")
        path.write_bytes(name.encode())
        store.register_pdf(root, "pdfs/"+path.name, original_filename=path.name)
    rows = [engine.ScreeningResult(name+".pdf", decision, "source", "") for name, decision in
            [("one","Likely Include"),("two","Likely Include"),("three","Likely Exclude")]]
    data = [engine.ExtractionResult("one.pdf", fields={"city":"Bern","city_quote":"Bern"}),
            engine.ExtractionResult("two.pdf", fields={}, status="partial", error="missing city")]
    auto = SimpleNamespace(screening_results=rows, extraction_results=data, extraction_fields=["city"])
    service.persist_workspace_processing_suggestions(web.session["workspace"], auto, display_names={})
    items = client.get("/api/workspace/fields").json["items"]
    assert {x["display_name"]: x["value"] for x in items} == {"one.pdf":"Bern", "two.pdf":""}
    assert store.get_prisma_ready_counts(root)["counts"]["partial_extractions"]["value"] == 1
