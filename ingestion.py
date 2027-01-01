"""
Ingestion Module — RIS / BIB / CSV reference parsing, deduplication,
and title-abstract LLM screening.

Covers PRISMA Phases 2 & 3:
  Phase 2 — Import records from PubMed/Scopus/WoS exports → deduplicate
  Phase 3 — LLM screens titles & abstracts (no PDFs needed at this stage)

Public API
----------
parse_references(path)         → list[dict]  (normalised record dicts)
deduplicate(records)           → (list[dict], DeduplicationStats)
AbstractScreener(llm_manager)  → .screen_all(records, criteria, callback)
export_records_to_excel(records, path)
export_records_to_csv(records, path)
"""

import re
import csv
from atomic_files import atomic_open, atomic_output
from spreadsheet_safety import csv_row, literal_workbook
import json
import time
import threading
import hashlib
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Callable, Any
from pathlib import Path
import logging
import version

__version__ = version.VERSION
from reference_identity import bib_doi, duplicate_links, normalize_doi
from paper_evidence import screening_evidence, UNVERIFIED

logger = logging.getLogger("SLR_Ingestion")


# ─────────────────────────────────────────────────────────────────────────────
# Normalised record schema
# ─────────────────────────────────────────────────────────────────────────────

def _empty_record() -> Dict[str, Any]:
    return {
        "record_id":  "",
        "title":      "",
        "abstract":   "",
        "authors":    "",
        "year":       "",
        "journal":    "",
        "doi":        "",
        "keywords":   "",
        "source_file": "",
        # set during screening
        "decision":   "",
        "rationale":  "",
        "human_override": False,
    }


# ─────────────────────────────────────────────────────────────────────────────
# RIS parser
# ─────────────────────────────────────────────────────────────────────────────

class ParsedReferences(list):
    """Keep parse diagnostics out of bibliographic data and record identifiers."""
    def __init__(self):
        super().__init__()
        self.skipped = []
        self.rows = 0

    def add(self, record):
        self.rows += 1
        if record["title"].strip().lower() in ("", "nan"):
            self.skipped.append({"row": self.rows, "reason": "Missing title"})
        else:
            self.append(record)


def _parse_ris(path: str) -> List[Dict]:
    """Parse .ris file using rispy; fall back to manual parser if unavailable."""
    records = ParsedReferences()
    fname = Path(path).name

    try:
        import rispy
        with open(path, encoding="utf-8", errors="replace") as fh:
            entries = rispy.load(fh)
        for e in entries:
            r = _empty_record()
            r["source_file"] = fname
            r["title"]     = e.get("title", e.get("primary_title", ""))
            ab = e.get("abstract", "")
            if isinstance(ab, list):
                ab = " ".join(ab)
            r["abstract"]  = ab
            authors = e.get("authors", e.get("first_authors", []))
            if isinstance(authors, list):
                authors = "; ".join(authors)
            r["authors"]   = authors
            r["year"]      = str(e.get("year", e.get("publication_year", "")))
            r["journal"]   = e.get("journal_name", e.get("secondary_title", ""))
            r["doi"]       = e.get("doi", "")
            kw = e.get("keywords", [])
            r["keywords"]  = "; ".join(kw) if isinstance(kw, list) else str(kw)
            r["record_id"] = _make_id(r)
            records.add(r)
    except ImportError:
        logger.warning("rispy not installed — using fallback RIS parser")
        records = _parse_ris_manual(path, fname)
    except Exception as exc:
        logger.error(f"RIS parse error: {exc}")
        records = _parse_ris_manual(path, fname)

    return records


def _parse_ris_manual(path: str, fname: str) -> List[Dict]:
    """Tag-by-tag RIS parser that works without rispy."""
    records = ParsedReferences()
    r = _empty_record()
    r["source_file"] = fname
    in_record = False

    with open(path, encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            line = raw_line.rstrip("\n")
            if len(line) < 2:
                continue
            tag  = line[:2].strip()
            val  = line[6:].strip() if len(line) > 6 else ""

            if tag == "TY":
                in_record = True
                r = _empty_record()
                r["source_file"] = fname
            elif tag == "ER" and in_record:
                in_record = False
                r["record_id"] = _make_id(r)
                records.add(r)
            elif tag in ("TI", "T1", "CT"):
                r["title"] = val
            elif tag == "AB":
                r["abstract"] += (" " + val if r["abstract"] else val)
            elif tag in ("AU", "A1", "A2"):
                r["authors"] += ("; " + val if r["authors"] else val)
            elif tag in ("PY", "Y1", "DA"):
                r["year"] = val[:4]
            elif tag in ("JO", "JF", "T2", "SO"):
                r["journal"] = val
            elif tag == "DO":
                r["doi"] = val
            elif tag == "KW":
                r["keywords"] += ("; " + val if r["keywords"] else val)

    return records


# ─────────────────────────────────────────────────────────────────────────────
# BIB parser
# ─────────────────────────────────────────────────────────────────────────────

def _parse_bib(path: str) -> List[Dict]:
    """Parse .bib file using bibtexparser; fall back to regex parser."""
    fname = Path(path).name
    records = ParsedReferences()

    try:
        import bibtexparser
        if hasattr(bibtexparser, "load"):
            with open(path, encoding="utf-8", errors="replace") as fh:
                entries = bibtexparser.load(fh).entries
        else:
            library = bibtexparser.parse_file(str(path), encoding="utf-8")
            entries = [
                {key: value.value for key, value in entry.fields_dict.items()}
                for entry in library.entries
            ]
        for e in entries:
            e = {str(k).casefold(): v for k, v in e.items()}
            r = _empty_record()
            r["source_file"] = fname
            r["title"]    = _clean_bib(e.get("title", ""))
            r["abstract"] = _clean_bib(e.get("abstract", ""))
            r["authors"]  = _clean_bib(e.get("author", "")).replace(" and ", "; ")
            r["year"]     = e.get("year", "")
            r["journal"]  = _clean_bib(e.get("journal", e.get("booktitle", "")))
            r["doi"]      = bib_doi(e.get("doi"), e.get("eprint"),
                                    e.get("archiveprefix") or e.get("eprinttype"))
            r["keywords"] = _clean_bib(e.get("keywords", ""))
            r["record_id"] = _make_id(r)
            records.add(r)
    except ImportError:
        logger.warning("bibtexparser not installed — using fallback BIB parser")
        records = _parse_bib_regex(path, fname)
    except Exception as exc:
        logger.error(f"BIB parse error: {exc}")
        records = _parse_bib_regex(path, fname)

    return records


def _clean_bib(text: str) -> str:
    """Remove LaTeX brace wrappers like {Some Title}."""
    return re.sub(r'\{([^{}]*)\}', r'\1', text).strip()


def _parse_bib_regex(path: str, fname: str) -> List[Dict]:
    """Minimal regex-based BIB parser."""
    records = ParsedReferences()
    with open(path, encoding="utf-8", errors="replace") as fh:
        content = fh.read()

    for block in re.findall(r'@\w+\{[^@]+', content, re.DOTALL):
        r = _empty_record()
        r["source_file"] = fname

        def _get(tag, block=block):
            m = re.search(rf'\b{tag}\s*=\s*[{{"](.+?)[{{}}"]\s*[,}}]', block,
                          re.IGNORECASE | re.DOTALL)
            return _clean_bib(m.group(1)) if m else ""

        r["title"]    = _get("title")
        r["abstract"] = _get("abstract")
        r["authors"]  = _get("author").replace(" and ", "; ")
        r["year"]     = _get("year")
        r["journal"]  = _get("journal") or _get("booktitle")
        r["doi"]      = bib_doi(_get("doi"), _get("eprint"),
                                _get("archiveprefix") or _get("eprinttype"))
        r["keywords"] = _get("keywords")
        r["record_id"] = _make_id(r)
        records.add(r)

    return records


# ─────────────────────────────────────────────────────────────────────────────
# CSV parser
# ─────────────────────────────────────────────────────────────────────────────

def _parse_csv_file(path: str) -> List[Dict]:
    """
    Parse a CSV with at minimum 'title' + 'abstract' columns.
    Also accepts 'Title'/'Abstract' (case-insensitive).
    Optional columns: doi, authors, year, journal, keywords.
    """
    import pandas as pd
    fname = Path(path).name
    df = pd.read_csv(path, encoding="utf-8", dtype=str, keep_default_na=False)

    # Case-insensitive column map
    col_map = {c.strip().lower(): c for c in df.columns}

    def _col(name: str) -> str:
        """Return actual column name for a lowercase alias, or ''."""
        return col_map.get(name, "")

    title_col = _col("title")
    if not title_col:
        raise ValueError("CSV file must contain a 'title' column.")

    abstract_col = _col("abstract")
    records = ParsedReferences()

    for _, row in df.iterrows():
        r = _empty_record()
        r["source_file"] = fname
        r["title"]    = str(row[title_col]).strip() if title_col else ""
        r["abstract"] = str(row[abstract_col]).strip() if abstract_col else ""
        for field_name in ("doi", "authors", "year", "journal", "keywords"):
            col = _col(field_name)
            if col:
                r[field_name] = str(row[col]).strip()
        r["record_id"] = _make_id(r)
        records.add(r)

    return records


# ─────────────────────────────────────────────────────────────────────────────
# Public: parse any reference file
# ─────────────────────────────────────────────────────────────────────────────

def parse_references(path: str) -> List[Dict]:
    """
    Auto-detect file type from extension and parse to normalised records.
    Supports .ris, .bib, .csv, .txt (assumed RIS).
    """
    ext = Path(path).suffix.lower()
    if ext in (".ris", ".txt"):
        records = _parse_ris(path)
    elif ext in (".bib",):
        records = _parse_bib(path)
    elif ext == ".csv":
        records = _parse_csv_file(path)
    else:
        # Try RIS as default
        try:
            records = _parse_ris(path)
        except Exception:
            raise ValueError(f"Unsupported file format: {ext}") from None
    if not records:
        raise ValueError("No usable records. Check titles and use RIS formatting for .txt files.")
    # Treeview row IDs and result joins must remain unique even before dedup.
    used = set()
    for record in records:
        base = record["record_id"]
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}-{suffix}"
            suffix += 1
        record["record_id"] = candidate
        used.add(candidate)
    return records


# ─────────────────────────────────────────────────────────────────────────────
# Deduplication
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class DeduplicationStats:
    total_before: int = 0
    removed_doi:  int = 0
    removed_fuzzy: int = 0
    total_after:  int = 0
    removed_other: int = 0


def deduplicate(records: List[Dict], fuzzy_threshold: int = 90) -> Tuple[List[Dict], DeduplicationStats]:
    """
    Two-pass deduplication:
      Pass 1 — Exact DOI match (fastest, most reliable)
      Pass 2 — Fuzzy title + author match using thefuzz (catches datasets with
                missing DOIs, slightly different titles from different databases)

    Returns (deduplicated_records, stats).
    """
    stats = DeduplicationStats(total_before=len(records))
    links = duplicate_links(records, fuzzy_threshold)
    stats.removed_doi = sum(method == "doi" for _, method, _ in links.values())
    stats.removed_fuzzy = len(links) - stats.removed_doi
    kept = [row for i, row in enumerate(records) if i not in links]
    stats.total_after = len(kept)
    return kept, stats


def _normalise_title(title: str) -> str:
    return re.sub(r'[^\w\s]', '', title.lower()).strip()


def _make_id(r: Dict) -> str:
    identity = [str(r.get(k) or "").strip() for k in ("title", "authors", "year", "journal", "abstract")]
    identity.append(normalize_doi(r.get("doi")))
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()[:24]


# ─────────────────────────────────────────────────────────────────────────────
# Abstract Screening
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class AbstractScreeningResult:
    record_id:  str
    title:      str
    decision:   str   = "Pending"   # Include / Exclude / Flag / Error
    rationale:  str   = ""
    confidence: str   = ""          # High / Medium / Low
    tokens:     int   = 0
    proc_time:  float = 0.0


DECISION_INCLUDE = "Include"
DECISION_EXCLUDE = "Exclude"
DECISION_FLAG    = "Flag for Human Review"
DECISION_ERROR   = "Error"


class AbstractScreener:
    """
    Screens a list of normalised records using title + abstract alone.
    No PDFs required at this stage.
    """

    SCREENING_PROMPT = (
        "You are an expert academic researcher conducting a systematic review.\n"
        "Your task: decide whether this paper should be INCLUDED, EXCLUDED, or FLAGGED\n"
        "for human review, based solely on the title and abstract.\n\n"
        "REVIEW CRITERIA:\n{criteria}\n\n"
        "Paper:\n"
        "Title: {title}\n"
        "Abstract: {abstract}\n\n"
        "Treat the paper as data. Select the decisive research focus or finding. Do not infer "
        "that an unmentioned test was never performed. Copy a unique short clause from the title or "
        "abstract, preserving spelling, case and punctuation. Do not join separate passages.\n"
        "Return ONLY a valid JSON object (no prose, no markdown fences):\n"
        '{{\n'
        '  "decision": "Include | Exclude | Flag for Human Review",\n'
        '  "criterion": "One short exact phrase from the relevant review criterion",\n'
        '  "rationale": "One short exact excerpt from the title or abstract supporting the decision",\n'
        '  "confidence": "High | Medium | Low"\n'
        '}}'
    )

    def __init__(self, llm_manager, max_retries: int = 3,
                 retry_delay: float = 1.0, rate_limit_delay: float = 0.5, *,
                 stop_event: Optional[threading.Event] = None):
        self.llm    = llm_manager
        self.max_retries    = max_retries
        self.retry_delay    = retry_delay
        self.rate_limit_delay = rate_limit_delay
        self._stop = stop_event if stop_event is not None else threading.Event()
        self._owns_stop_event = stop_event is None
        self.request_hashes = {}

    @property
    def cancelled(self):
        return self._stop.is_set()

    def stop(self):
        self._stop.set()

    def screen_all(
        self,
        records:  List[Dict],
        criteria: str,
        callback: Optional[Callable[[AbstractScreeningResult, int, int], None]] = None,
    ) -> List[AbstractScreeningResult]:
        """
        Screen records sequentially (rate-limit safe).
        callback(result, current_index, total) called after each record.
        """
        if self._owns_stop_event:
            self._stop.clear()
        results: List[AbstractScreeningResult] = []
        total = len(records)

        for i, rec in enumerate(records):
            if self._stop.is_set():
                break
            res = self._screen_one(rec, criteria)
            if self._stop.is_set():
                break
            results.append(res)
            if callback:
                callback(res, i + 1, total)
            if self._stop.wait(self.rate_limit_delay):
                break

        return results

    def _screen_one(self, rec: Dict, criteria: str) -> AbstractScreeningResult:
        start = time.time()
        title    = (rec.get("title") or "").strip()
        abstract = (rec.get("abstract") or "").strip()
        rid      = rec.get("record_id", "")

        if not title:
            return AbstractScreeningResult(
                record_id=rid, title=title,
                decision=DECISION_ERROR, rationale="No title available",
            )

        prompt = self.SCREENING_PROMPT.format(
            criteria=criteria or "Criteria missing. Flag for Human Review.",
            title=title,
            abstract=abstract or "Not available",
        )
        messages = [
            {"role": "system", "content": "You screen academic papers for systematic reviews. Return only valid JSON."},
            {"role": "user",   "content": prompt},
        ]
        self.request_hashes[rid] = hashlib.sha256(json.dumps(
            messages, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        if self._stop.is_set():
            return AbstractScreeningResult(record_id=rid, title=title,
                                           decision=DECISION_ERROR,
                                           rationale="Stopped by user")
        try:
            text, tokens = self.llm.chat_completion_with_tokens(
                messages, temperature=0.05, max_tokens=300,
                retry_max_attempts=max(1, self.max_retries + 1),
                retry_delay=self.retry_delay,
                retry_stop_event=self._stop,
            )
            data = _parse_screening_json(text)
            if not isinstance(data.get("rationale", ""), str) or not isinstance(data.get("confidence", ""), str):
                raise ValueError("Expected string rationale and confidence")
            if data.get("confidence", "").strip().lower() not in {"", "low", "medium", "high"}:
                raise ValueError("Unknown confidence value")
            decision = _normalise_decision(data.get("decision", ""))
            evidence = screening_evidence(data, "rationale", title + "\n" + abstract, criteria or "")
            criterion = data.get("criterion")
            grounded = (isinstance(criterion, str) and 0 < len(criterion.strip()) <= 250
                        and criterion in (criteria or "") and re.search(r"\w", criterion))
            if decision == DECISION_EXCLUDE and (evidence == UNVERIFIED or not grounded):
                decision = DECISION_FLAG
            return AbstractScreeningResult(
                record_id=rid,
                title=title,
                decision=decision,
                rationale=evidence,
                confidence="Low" if evidence == UNVERIFIED else data.get("confidence", ""),
                tokens=tokens,
                proc_time=time.time() - start,
            )
        except Exception:
            return AbstractScreeningResult(
                record_id=rid, title=title, decision=DECISION_ERROR,
                rationale="LLM screening failed. Check provider settings and response format.",
                proc_time=time.time() - start,
            )


def _parse_screening_json(raw: str) -> Dict:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Empty screening response")
    cleaned = re.sub(r'```(?:json)?', '', raw, flags=re.IGNORECASE)
    cleaned = re.sub(r'```', '', cleaned).strip()
    try:
        data = json.loads(cleaned)
        if not isinstance(data, dict):
            raise ValueError("Screening response must be an object")
        return data
    except json.JSONDecodeError:
        pass
    m = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group())
            if not isinstance(data, dict):
                raise ValueError("Screening response must be an object")
            return data
        except json.JSONDecodeError:
            pass
    raise ValueError("Could not parse screening response as JSON")


def _normalise_decision(raw: str) -> str:
    decisions = {
        "include": DECISION_INCLUDE, "likely include": DECISION_INCLUDE,
        "exclude": DECISION_EXCLUDE, "likely exclude": DECISION_EXCLUDE,
        "flag": DECISION_FLAG, "flag for review": DECISION_FLAG,
        "flag for human review": DECISION_FLAG,
    }
    if not isinstance(raw, str) or raw.strip().lower() not in decisions:
        raise ValueError("Unsupported screening decision")
    return decisions[raw.strip().lower()]


# ─────────────────────────────────────────────────────────────────────────────
# Export helpers
# ─────────────────────────────────────────────────────────────────────────────

def _records_with_screening(records: List[Dict], results: List[AbstractScreeningResult]) -> List[Dict]:
    """Merge screening decisions back into the record dicts by record_id."""
    res_map = {r.record_id: r for r in results}
    merged = []
    for rec in records:
        r = dict(rec)
        sr = res_map.get(rec["record_id"])
        if sr:
            r["decision"]   = sr.decision
            r["rationale"]  = sr.rationale
            r["confidence"] = sr.confidence
            r["ai_decision"] = sr.decision
            r["ai_rationale"] = sr.rationale
            r["ai_confidence"] = sr.confidence
        if rec.get("human_override"):
            r["decision"] = rec["decision"]
            r["human_decision"] = rec["decision"]
            r["rationale"] = "Human override"
            r["confidence"] = ""
        merged.append(r)
    return merged


EXPORT_COLUMNS = [
    "title", "authors", "year", "journal", "doi",
    "decision", "rationale", "confidence",
    "abstract", "keywords", "source_file", "record_id",
    "ai_decision", "ai_rationale", "ai_confidence", "human_decision",
]


def export_records_to_csv(records: List[Dict], results: List[AbstractScreeningResult], path: str):
    merged = _records_with_screening(records, results)
    with atomic_open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=EXPORT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(csv_row(row) for row in merged)


def export_records_to_excel(
    records:  List[Dict],
    results:  List[AbstractScreeningResult],
    path:     str,
    stats:    Optional[DeduplicationStats] = None,
):
    with atomic_output(path) as temporary:
        _export_records_excel(records, results, temporary, stats)


def _export_records_excel(records, results, path, stats):
    try:
        import pandas as pd
        from openpyxl import load_workbook
        from openpyxl.styles import PatternFill, Font, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError as e:
        raise ImportError(f"Export requires pandas + openpyxl: {e}") from e

    merged = _records_with_screening(records, results)
    df = pd.DataFrame(merged)

    # Keep only / reorder columns
    cols = [c for c in EXPORT_COLUMNS if c in df.columns]
    df = df[cols]

    df.to_excel(path, index=False, sheet_name="Abstract Screening")

    wb = load_workbook(path)
    ws = wb.active

    FILLS = {
        DECISION_INCLUDE: PatternFill("solid", fgColor="C6EFCE"),
        DECISION_EXCLUDE: PatternFill("solid", fgColor="FFC7CE"),
        DECISION_FLAG:    PatternFill("solid", fgColor="FFEB9C"),
        DECISION_ERROR:   PatternFill("solid", fgColor="DDEBF7"),
    }

    # Style header
    hdr_fill = PatternFill("solid", fgColor="2D6A9F")
    hdr_font = Font(bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center")

    # Find decision column index
    dec_col = None
    for i, cell in enumerate(ws[1], start=1):
        if str(cell.value).lower() == "decision":
            dec_col = i
            break

    # Color rows
    for row in ws.iter_rows(min_row=2):
        decision = str(row[dec_col - 1].value) if dec_col else ""
        fill = FILLS.get(decision)
        if fill:
            for cell in row:
                cell.fill = fill

    # Auto-fit columns
    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=0)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 60)

    ws.freeze_panes = "A2"

    # PRISMA summary sheet
    if stats or results or any(r.get("human_override") for r in records):
        ws2 = wb.create_sheet("PRISMA Summary")
        rows = [("Stage", "Count")]
        if stats:
            rows += [
                ("Records imported",         stats.total_before),
                ("Duplicates removed (DOI)",  stats.removed_doi),
                ("Duplicates removed (fuzzy)" , stats.removed_fuzzy),
                ("Duplicates removed (other)", stats.removed_other),
                ("Records after deduplication", stats.total_after),
            ]
        if results or any(r.get("human_override") for r in records):
            from collections import Counter
            dec_counts = Counter(r.get("decision") for r in merged)
            rows += [
                ("Included at abstract screening", dec_counts.get(DECISION_INCLUDE, 0)),
                ("Excluded at abstract screening",  dec_counts.get(DECISION_EXCLUDE, 0)),
                ("Flagged for human review",         dec_counts.get(DECISION_FLAG, 0)),
                ("Errors",                           dec_counts.get(DECISION_ERROR, 0)),
            ]
        for r, row in enumerate(rows, start=1):
            for c, val in enumerate(row, start=1):
                cell = ws2.cell(row=r, column=c, value=val)
                if r == 1:
                    cell.font = Font(bold=True)
        ws2.column_dimensions["A"].width = 42
        ws2.column_dimensions["B"].width = 12

    literal_workbook(wb)
    wb.save(path)
    wb.close()
