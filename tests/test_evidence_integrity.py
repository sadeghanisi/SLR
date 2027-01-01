"""Regression tests use synthetic records and deterministic model responses."""
import json
from types import SimpleNamespace

import pytest

import housing_enhanced as engine
import ingestion
import workspace_store as store
from paper_evidence import EvidenceIndex, UNVERIFIED, ordered_byline, screening_evidence, verify_fields
from reference_identity import bib_doi, duplicate_links
from WebApp.services.processing_service import processing_counters


def test_cross_source_eprint_preserves_publication_doi(tmp_path):
    paper = tmp_path / "sources.bib"
    paper.write_text(
        "@misc{x,title={Example for a test paper}, eprint={2301.12345v3}, archivePrefix={arXiv}, "
        "year={2024}, author={Avery Smith}}\n", encoding="utf-8",
    )
    citation = ingestion.parse_references(str(paper))[0]
    assert citation["doi"] == "10.48550/arXiv.2301.12345"
    assert ingestion._parse_bib_regex(str(paper), paper.name)[0]["doi"] == citation["doi"]
    rows = [citation, dict(citation, doi="https://doi.org/10.48550/arxiv.2301.12345",
                           year="2023", authors="Smith, Avery"), dict(citation, doi="10.123/alternate")]
    assert duplicate_links(rows) == {1: (0, "doi", 100.0)}
    assert bib_doi("10.123/alternate", "2301.12345", "arXiv") == "10.123/alternate"
    assert not bib_doi("", "2301.12345", "another")
    assert not bib_doi("", "2301.12345evil", "arXiv")


def test_author_format_does_not_change_identity_or_hide_conflicts():
    a = dict(title="Measurement of light in stars", authors="Yu, Li; Wood, Sam", year="2025")
    b = dict(a, authors="Li Yu; Sam Wood")
    assert duplicate_links([a, b])[1][:2] == (0, "fuzzy")
    assert not duplicate_links([a, dict(b, year="2024")])
    assert not duplicate_links([a, dict(b, authors="Sam Wood; Li Yu")])


def test_layout_match_returns_exact_original_offsets():
    text = "A report of **25**\nparticipants, all enrolled."
    quote, i = EvidenceIndex(text).locate("report of 25 participants")
    assert text[i:i+len(quote)] == quote == "report of **25**\nparticipants"
    assert EvidenceIndex("25\npeople and 25\tpeople").locate("25 people") is None
    assert EvidenceIndex(text).locate("50 participants") is None


def test_independent_field_validation_and_author_order():
    fields = dict(first_author="Doe", first_author_quote="J. Doe", count="200", count_quote="20 patients",
                  city="Boston", city_quote="Boston", date="Not reported", date_quote="Birth",
                  region="Not reported", region_quote="Not reported")
    values, issues = verify_fields(["first_author","count","city","date","region"], fields,
                                   "A. Kim, J. Doe studied 20 patients in Boston.", "Kim, A.; Doe, J.", confirmed={"region"})
    assert set(issues) == {"first_author", "count", "date"}
    assert values["city"] == "Boston" and values["region"] == "Not reported"
    assert values["region_offset"] is None
    assert all(k not in values for k in issues)


def test_paper_header_order_leaves_article_columns_alone():
    def line(x, y, text):
        return dict(bbox=(x, y, x+10, y+2), dir=(1, 0), spans=[dict(text=text)])
    page = SimpleNamespace(get_text=lambda *a,**kw: dict(blocks=[dict(lines=[
        line(10, 80, "A study"), line(400, 101, "B. Doe"),
        line(40, 103, "A. Kim"), line(30, 250, "Abstract"),
    ])]))
    source = "A study\nB. Doe\nA. Kim\n**Abstract**\nUnchanged text\nColumn two"
    fixed = ordered_byline(page, source)
    assert fixed.index("A. Kim") < fixed.index("B. Doe")
    assert fixed.endswith("**Abstract**\nUnchanged text\nColumn two")


def test_screening_never_publishes_unsupported_explanations():
    data = {"reasoning":"There was no evaluation", "criterion":"fiction"}
    assert screening_evidence(data, "reasoning", "A study", "Study") == UNVERIFIED
    data.update(evidence="A study", criterion="Empirical")
    assert screening_evidence(data, "reasoning", "A study", "Empirical research") == (
        "Criterion: Empirical\nSource: A study"
    )


def test_abstract_screen_unsupported_claim_is_marked_for_review():
    model = SimpleNamespace(chat_completion_with_tokens=lambda *a,**kw: (
        json.dumps(dict(decision="Exclude",rationale="Invented benchmark",confidence="High")), 1))
    result = ingestion.AbstractScreener(model)._screen_one(dict(title="A study"), "Human studies")
    assert result.rationale == UNVERIFIED and result.confidence == "Low"
    assert result.decision == ingestion.DECISION_FLAG


def test_partial_schema_never_caches_incomplete_values(tmp_path, monkeypatch):
    monkeypatch.setattr(engine.SystematicReviewAutomation, "_init_llm", lambda self: object())
    auto = engine.SystematicReviewAutomation("", str(tmp_path), output_folder=str(tmp_path/"out"),
                                            extraction_fields=["city","count"])
    try:
        schema = auto._generate_dynamic_schema()
        with pytest.raises(ValueError):
            schema.model_validate({})
        answers = iter([dict(city="Boston", city_quote="Boston"),
                        dict(city="Boston", city_quote="Boston", count="12", count_quote="12 patients")])
        monkeypatch.setattr(auto,"_llm_structured_call",lambda m,s: (s.model_validate(next(answers)), 4))
        args = ("Boston had 12 patients","paper.pdf")
        first = auto.extract_data(*args)
        assert first.status == "partial" and first.fields["city"] == "Boston"
        assert "count" not in first.fields and "count" in first.error
        second = auto.extract_data(*args)
        assert second.status == "success" and second.fields["count"] == "12"
        assert auto.extract_data(*args).api_tokens_used == 0
    finally:
        auto.close()


def test_failed_paper_count_includes_extraction_without_double_count():
    screen = [dict(filename="a", decision="Likely Include"), dict(filename="b",decision="Error"),
              dict(filename="c",decision="Likely Include")]
    rows = [dict(filename="a",status="failed"),dict(filename="b",status="failed"),dict(filename="c",status="partial")]
    counted = processing_counters(screen,3,rows)
    assert (counted["processed_files"],counted["included"],counted["failed"]) == (3,2,2)


def test_workspace_counts_latest_extraction_separately_from_screen(tmp_path):
    root = tmp_path/"Review"
    store.create_workspace(root)
    pdf = root/"pdfs"/"test.pdf"
    pdf.write_bytes(b"%PDF-example")
    row = store.register_pdf(root, "pdfs/test.pdf", original_filename="test.pdf")
    rid = store.ensure_record_for_pdf(root, row["pdf_id"])
    for status, failed, partial in [("failed",1,0), ("partial",0,1), ("success",0,0)]:
        store.add_ai_suggestion(root, record_id=rid, pdf_id=row["pdf_id"], stage="full_text",
                                decision="Likely Include", metadata={"extraction_status":status})
        counts = store.get_prisma_ready_counts(root)["counts"]
        assert counts["failed_processing_items"]["value"] == failed
        assert counts["failed_extractions"]["value"] == failed
        assert counts["partial_extractions"]["value"] == partial
