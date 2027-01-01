"""Synthetic evidence, document coverage and reviewer regressions."""
import json

import pytest

from housing_enhanced import SystematicReviewAutomation as Engine
from paper_evidence import EvidenceIndex, source_details, text_windows, verify_fields
from reference_identity import study_pairs


@pytest.mark.parametrize("value, quote", [
    ("5%", "The cohort included 5 participants."),
    ("5", "The effect size was -5 units."),
    ("5", "The effect size was −5 units."),
    ("5", "The value was 0.5 units."),
    ("3.4 mg", "The sample weighed 7 kg."),
    ("3.4 mg", "The sample weighed 3.4 kg."),
    ("Yes", "None of the models met the threshold."),
    ("Paris", "The trial was conducted in Rome."),
    ("Not reported", "Not reported"),
])
def test_unsubstantiated_answers_fail_closed(value, quote):
    values, issues = verify_fields(["result"], {"result": value, "result_quote": quote},
                                   quote + " A measurement was reported.")
    assert "result" in issues and not values


def test_unique_exact_span_and_original_location():
    text = "# Methods\nA measured 5%.\n\n# Results\nB measured 5%."
    assert EvidenceIndex(text).locate("measured 5%.") is None
    quote, offset = EvidenceIndex(text).locate("B measured 5%.")
    location = source_details(text, offset, quote, [0, text.index("# Results")], 3)
    assert location["page"] == "4" and location["section"] == "Results"
    assert quote in location["context"]


@pytest.mark.parametrize("limit", [1, 3, 32, 75, 400])
def test_windows_cover_every_character(limit):
    text = "word " * 30 + "\n\n# Methods\n" + "result " * 100
    covered = set()
    for start, piece in text_windows(text, limit, sections=["methods"]):
        assert 0 < len(piece) <= limit and piece == text[start:start+len(piece)]
        covered.update(range(start, start + len(piece)))
    assert len(covered) == len(text)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(Engine, "_init_llm", lambda self: object())
    auto = Engine("", str(tmp_path), output_folder=str(tmp_path/"out"), extraction_fields=["result"],
                  advanced_config={"max_chars": 80, "two_stage_chars": 20}, two_stage_screening=True)
    monkeypatch.setattr(auto, "_generate_dynamic_schema", lambda: None)
    yield auto
    auto.close()


def responses(engine, monkeypatch, *answers):
    calls = []
    def reply(messages, **kwargs):
        calls.append(messages)
        return json.dumps(answers[len(calls)-1]), 5
    monkeypatch.setattr(engine, "_llm_call", reply)
    return calls


def test_unsupported_first_pass_exclusion_continues(engine, monkeypatch):
    paper = "Cover page. Methods show an eligible design."
    monkeypatch.setattr(engine, "extract_text_from_pdf", lambda _: (paper, True))
    calls = responses(engine, monkeypatch,
                      dict(decision="Likely Exclude", reasoning="invented"),
                      dict(decision="Likely Include", reasoning="eligible design"),
                      dict(result="design", result_quote="design"))
    screening, extraction = engine._process_one(engine.pdf_folder/"example.pdf")
    assert engine._first_pass["example.pdf"].decision == "Flag for Human Review"
    assert screening.decision == "Likely Include" and extraction.status == "success"
    assert len(calls) == 3


def test_second_search_recovers_value_and_tracks_tokens(engine, monkeypatch):
    calls = responses(engine, monkeypatch,
                      dict(result="Not reported", result_quote="Not reported"),
                      dict(result="42%", result_quote="attained 42%"))
    outcome = engine.extract_data("The model attained 42%.", "x.pdf")
    assert outcome.fields["result"] == "42%"
    assert outcome.api_tokens_used == 10 and len(calls) == 2
    assert "Second search" in calls[1][1]["content"]
    assert engine.extract_data("The model attained 42%.", "x.pdf").api_tokens_used == 0


def test_second_reading_detects_wrong_interpretation(engine, monkeypatch):
    calls = responses(engine, monkeypatch, dict(result="Yes", result_quote="prior work"),
                      dict(result="No", result_quote="not our result"))
    outcome = engine.extract_data("It was prior work, not our result.", "x.pdf")
    assert len(calls) == 2 and outcome.status == "failed"
    assert "disagree" in outcome.error


def test_long_paper_late_value_beats_absence_and_has_full_offset(engine, monkeypatch):
    text = "a"*75 + " text continued. Result Boston."
    engine._page_starts["x.pdf"] = [0, 75]
    absent = dict(result="Not reported", result_quote="Not reported")
    calls = responses(engine, monkeypatch, absent, absent, dict(result="Boston", result_quote="Boston"))
    outcome = engine.extract_data(text, "x.pdf")
    assert len(calls) == 3
    assert outcome.fields["result_offset"] == text.index("Boston")
    assert outcome.fields["result_page"] == "2"
    assert "Boston" in calls[-1][1]["content"]


def test_conflicting_sections_never_silently_overwrite(engine, monkeypatch):
    text = "Boston" + "a"*80 + "Chicago"
    responses(engine, monkeypatch, dict(result="Boston", result_quote="Boston"),
              dict(result="Chicago", result_quote="Chicago"))
    result = engine.extract_data(text, "x.pdf")
    assert result.status == "failed" and "conflicting section values" in result.error
    responses(engine, monkeypatch, dict(decision="Likely Exclude", reasoning="Boston"),
              dict(decision="Likely Include", reasoning="Chicago"))
    assert engine.screen_article(text, "x.pdf").decision == "Flag for Human Review"


def test_version_suggestions_require_unique_compatible_pair():
    pre = dict(record_id="a", title="The effect of a new intervention", journal="arXiv",
               authors="Ortiz, Alma", year="2024", doi="10.48550/arxiv.0000.11111")
    pub = dict(pre, record_id="b", journal="Example journal", authors="Alma Ortiz", year="2025", doi="10.1/b")
    assert list(study_pairs([pre, pub])) == [("a", "b")]
    assert not list(study_pairs([pre, pub, dict(pub, record_id="c")]))
    for change in [dict(authors="Sam Chen"), dict(year="2010"), dict(journal="arXiv"), dict(doi=pre["doi"])]:
        assert not list(study_pairs([pre, dict(pub, **change)]))


def test_exact_open_markup_and_line_break_with_offset():
    source = "The _trial con-_\n_tinued for seven_ days."
    assert EvidenceIndex(source).locate("con-_\n_tinued") == ("con-_\n_tinued", source.index("con-"))
    q, i = EvidenceIndex(source).locate("trial continued for seven")
    assert source[i:i+len(q)] == q == "trial con-_\n_tinued for seven"
    assert EvidenceIndex("trial con- tinued").locate("trial continued") is None


def test_repeated_author_located_only_in_byline():
    text = "# Trial\n**Ana Smith** and Jo Lee\n**Abstract**\nText\nCorrespondence Ana Smith"
    result, errors = verify_fields(["first_author"], dict(first_author="Smith", first_author_quote="Ana Smith"),
                                    text, "Smith, Ana", confirmed={"first_author"})
    assert not errors and result["first_author_offset"] == text.index("Ana Smith")


def test_second_reading_cannot_override_explicit_conflicts():
    values, issues = verify_fields(["city", "sample_size"],
                                   dict(city="Rome", city_quote="Paris",
                                        sample_size="Not reported", sample_size_quote="Not reported"),
                                   "Location Paris. Sample size: 27", confirmed={"city","sample_size"})
    assert not values and set(issues) == {"city","sample_size"}
