"""End-to-end validation of source scoping and optional independent challenges."""
import json

import pytest

from evidence_review import (Document, Field, extraction_material, parse_fields, reasoning_options,
                             resolve_field)
from housing_enhanced import SystematicReviewAutomation as Engine, validate_extraction_fields


def test_global_uniqueness_within_the_requested_section():
    text = "Title\n**Abstract.** Our approach attained 82.1% accuracy.\n**1** **Introduction**\n"
    text += "Our approach attained 82.1% accuracy."
    doc = Document(text)
    specs = parse_fields(["accuracy"], "accuracy = absolute accuracy percentage, digits in the ABSTRACT ONLY.")
    assert specs["accuracy"].type == "percent"
    raw = {"accuracy": "82.1", "accuracy_quote": "attained 82.1%"}
    values, issues = doc.verify(specs, raw, (0, len(text)), "", specs)
    assert not issues
    pos = values["accuracy_offset"]
    quote = values["accuracy_quote"]
    assert text[pos:pos+len(quote)] == quote and pos < text.index("Introduction")
    assert doc.span(pos, pos+len(quote)).id == values["accuracy_passage_id"]
    other = {"accuracy": Field("accuracy", "percent")}
    assert doc.verify(other, raw, (0, len(text)), "", other)[1]
    assert doc.verify(other, raw, (0, 52), "", other)[1]


@pytest.mark.parametrize("source", [
    "Title without an abstract\nOur outcome was 77%.",
    "Abstract\nOur outcome was 77%.\nAbstract\nMissing.\nIntroduction\nBody",
    "Abstract\nOur outcome was 77%.",
    "Abstract\nNo results.\n1. Introduction\nOur outcome was 77%.",
    "Abstract\nOutcome was 77%. Test was 77%.\nIntroduction\nText",
])
def test_uncertain_scopes_and_ambiguous_quotes_stay_unresolved(source):
    doc = Document(source)
    specs = parse_fields(["rate | percent | abstract | Test success"])
    raw = {"rate": "77", "rate_quote": "was 77%"}
    values, issues = doc.verify(specs, raw, (0, len(source)), "", specs)
    assert not values and "rate" in issues


@pytest.mark.parametrize("value,quote,sentence,kind", [
    ("5", "5", "The measured change was -5.", "number"),
    ("Yes", "reported success", "No prior study reported success.", "boolean"),
    ("7", "7", "We evaluated 7 cases.", "percent"),
    ("9", "9%", "The top-1 error rate was 9%.", "percent"),
    ("3 kg", "3 kg", "The ratio was 3 kg/m.", "text"),
    ("OtherNet", "our method", "We refer to our method as TrialNet.", "family"),
])
def test_short_fragment_cannot_override_original_statement(value, quote, sentence, kind):
    spec = Field("measure", kind, "full", "Absolute test accuracy")
    fields, problems = Document(sentence).verify(
        {"measure": spec}, {"measure": value, "measure_quote": quote}, (0, len(sentence)), "", ["measure"])
    assert not fields and problems


def test_typed_fields_roundtrip_and_collision_guards():
    spec = dict(name="best", type="version", definition="Final evaluated generation", section="results")
    assert parse_fields([spec])["best"].instruction() == spec
    assert parse_fields(["plain"])["plain"] == Field("plain")
    for fields in [["field | text | imaginary | Example"], ["foo", "foo_passage_id"],
                   ["score", "Score | number | full | Definition"], ["a | schema"],
                   [{"name":"x", "section":"full", "definition":"in abstract only"}]]:
        with pytest.raises(ValueError):
            validate_extraction_fields(fields)


def test_review_rebuilds_only_an_offered_source_passage():
    text = "We introduce TrialNet. We evaluated TrialNet on new cases."
    doc = Document(text)
    spec = Field("family", "family")
    readings = [{"family": "TrialNet", "family_quote": "We introduce *TrialNet*."}]*2
    window = (0, len(text))
    pools, payload = extraction_material(doc, {"family": spec}, window, readings, "")
    pool = pools["family"]
    pid = next(iter(pool))
    assert "family_quote" not in json.dumps(payload)
    choice = dict(value="TrialNet", passage_id=pid, supported=True, quote="fabricated")
    values, error = resolve_field(doc, spec, pool, choice, readings, window, "")
    assert not error and values["family_quote"] == "We introduce TrialNet."
    for bad in [dict(choice, passage_id="P999"), dict(choice, value="Trial"),
                dict(choice, supported="true"), dict(choice, passage_id=[])]:
        assert not resolve_field(doc, spec, pool, bad, readings, window, "")[0]
    assert Document(text+"!").passages((0,len(text)))[0].id != pid


class Reviewer:
    def __init__(self, conflict=False):
        self.conflict = conflict
        self.calls = []

    def chat_completion_with_tokens(self, messages, **options):
        user = json.loads(messages[1]["content"])
        self.calls.append((user, options))
        pid = next(iter(user["passages"]))
        if "windows" in user:
            result = dict(decision="Likely Exclude", criterion="Exclude simulations",
                          passage_id=pid, conflict=self.conflict)
        else:
            result = {"family": dict(value="TrialNet", passage_id=pid, supported=not self.conflict)}
        return json.dumps(result), 6


@pytest.fixture
def workflow(tmp_path, monkeypatch):
    reviewer = Reviewer()
    monkeypatch.setattr(Engine, "_init_llm", lambda self, model=None: reviewer if model else object())
    auto = Engine("", str(tmp_path), output_folder=str(tmp_path/"out"),
                  llm_provider="Custom OpenAI-Compatible", llm_model="qwen3.8-flash",
                  screening_prompt="Exclude simulations. Include trials.",
                  extraction_fields=["family | family | full | Name of proposed method"],
                  advanced_config={"max_chars": 80, "adjudicator_model": "deepseek-v4.1-flash",
                                   "adaptive_reasoning": True})
    monkeypatch.setattr(auto, "_generate_dynamic_schema", lambda: None)
    yield auto, reviewer
    auto.close()


def test_document_review_resolves_citation_failure_and_preserves_windows(workflow, monkeypatch):
    auto, reviewer = workflow
    text = "We report simulations. " + "Word "*12 + "More numerical tests."
    exclude = dict(decision="Likely Exclude", criterion="Exclude simulations")
    replies = iter([dict(exclude, reasoning="We report simulations."), dict(exclude, reasoning="invented")])
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **k: (json.dumps(next(replies)), 2))
    result = auto.screen_article(text, "p.pdf")
    assert result.decision == "Likely Exclude" and result.api_tokens_used == 10
    assert len(result.window_evidence) == 2 and not result.window_evidence[1]["quote"]
    assert "invented" not in str(result.window_evidence)
    assert reviewer.calls[0][1]["reasoning_effort"] == "high"
    assert auto.screen_article(text, "p.pdf").api_tokens_used == 0


@pytest.mark.parametrize("decision", ["Likely Include", "Flag for Review", "Likely Exclude"])
def test_conflict_or_uncertainty_blocks_exclusion(workflow, monkeypatch, decision):
    auto, reviewer = workflow
    reviewer.conflict = True
    text = "We report simulations. " + "Word "*12 + "More numerical tests."
    replies = iter([dict(decision="Likely Exclude", criterion="Exclude simulations", reasoning="simulations."),
                    dict(decision=decision, criterion="Include trials", reasoning="More numerical tests.")])
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **k: (json.dumps(next(replies)), 2))
    assert auto.screen_article(text, "p.pdf").decision == "Flag for Human Review"
    assert len(reviewer.calls) == int(decision == "Likely Exclude")


def test_unverified_rule_blocks_single_exclusion(workflow, monkeypatch):
    auto, reviewer = workflow
    raw = dict(decision="Likely Exclude", criterion="not a criterion", reasoning="simulations")
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **k: (json.dumps(raw), 2))
    assert auto.screen_article("We ran simulations.", "p.pdf").decision == "Flag for Human Review"
    assert not reviewer.calls


def test_independent_review_requires_supported_id_and_is_auditable(workflow, monkeypatch):
    auto, reviewer = workflow
    text = "We introduce TrialNet. Earlier methods were slower."
    raw = dict(family="TrialNet", family_quote="badly copied phrase")
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **k: (json.dumps(raw), 3))
    reviewer.conflict = True
    assert auto.extract_data(text, "p.pdf").status == "failed"
    reviewer.conflict = False
    result = auto.extract_data(text, "p.pdf")
    assert result.status == "success" and result.api_tokens_used == 12
    assert result.fields["family_quote"] == "We introduce TrialNet."
    ledger = auto.audit_ledger.read_text("utf8")
    check = json.loads(ledger.splitlines()[-1])["review_calls"][0]
    assert check["model"] == "deepseek-v4.1-flash" and check["status"] == "verified"
    assert text not in ledger and "badly copied phrase" not in ledger


def test_adaptive_options_are_opt_in_and_capability_limited():
    p = "Custom OpenAI-Compatible"
    assert not reasoning_options(p, "qwen3.8-flash", False, "high")
    assert not reasoning_options(p, "unknown", True, "high")
    assert not reasoning_options("OpenAI", "qwen3.8-flash", True, "high")
    assert reasoning_options(p, "qwen3.8-flash", True, "medium")["reasoning_effort"] == "medium"
    assert reasoning_options(p, "deepseek-v4.1-flash", True, "none")["enable_thinking"] is False


def test_adjudicator_cannot_be_the_primary(tmp_path):
    with pytest.raises(ValueError, match="different model"):
        Engine("", str(tmp_path), llm_model="Demo", advanced_config={"adjudicator_model": " DEMO "})


def test_candidates_exclude_invalid_negation_and_share_supported_spans():
    text = ("TrialNet improved object detection on the test set. "
            "Our baseline had no significant gains on detection. "
            "TrialNet also performed better on other measures.")
    doc = Document(text)
    specs = parse_fields(["family | family | full | New architecture",
                          "detection | boolean | full | Did they evaluate object detection?"])
    readings = [{"family": "TrialNet", "detection": "Yes"}]*2
    pools, payload = extraction_material(doc, specs, (0, len(text)), readings, "")
    first = doc.passages((0, len(text)))[0].id
    assert first in pools["family"] and first in pools["detection"]
    assert first in payload["fields"]["detection"]["candidates"]
    assert all("no significant" not in p.text for p in pools["detection"].values())


def test_challenge_absence_requires_complete_scope_and_an_independent_search(workflow, monkeypatch):
    auto, reviewer = workflow
    auto.field_specs = parse_fields(["rate | percent | abstract | Absolute accuracy"])
    auto.extraction_fields = ["rate"]
    text = "Abstract\nError rate was 5%.\nIntroduction\nBody score was 95%."
    readings = iter([{"rate": "95", "rate_quote": "95%"},
                     {"rate": "Not reported", "rate_quote": "Not reported"}])
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **k: (json.dumps(next(readings)), 2))

    def review(messages, **kwargs):
        payload = json.loads(messages[1]["content"])
        assert payload["section"] == "Abstract\nError rate was 5%.\n"
        assert kwargs["reasoning_effort"] == "high"
        return json.dumps({"rate": {"value": "Not reported", "quote": "Not reported"}}), 9

    monkeypatch.setattr(reviewer, "chat_completion_with_tokens", review)
    result = auto.extract_data(text, "paper.pdf")
    assert result.api_tokens_used == 13 and result.fields["rate"] == "Not reported"
    assert result.fields["rate_offset"] is None


def test_a_verified_competing_value_disallows_absence(workflow, monkeypatch):
    auto, reviewer = workflow
    text = "The authors proposed TrialNet."
    readings = iter([{"family": "Not reported", "family_quote": "Not reported"},
                     {"family": "TrialNet", "family_quote": "proposed TrialNet"}])
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **k: (json.dumps(next(readings)), 2))
    reviewer.conflict = True
    result = auto.extract_data(text, "paper.pdf")
    assert result.status == "failed" and "family" not in result.fields
    assert "section" not in reviewer.calls[0][0]


def test_definitions_and_second_reviewer_invalidate_cached_results(tmp_path):
    keys = set()
    cases = [("abstract", "", False), ("full", "", False), ("full", "judge", False),
             ("full", "another", False), ("full", "another", True)]
    for scope, reviewer, adaptive in cases:
        auto = Engine("", str(tmp_path), output_folder=str(tmp_path/"out"), llm_model="primary",
                      extraction_fields=[f"measure | percent | {scope} | Test accuracy"],
                      advanced_config=dict(dry_run=True, adjudicator_model=reviewer, adaptive_reasoning=adaptive))
        try:
            keys.add(auto._cache_key_context(kind="extraction", text="Abstract\nTest\nIntroduction\nBody",
                                             prompt="Read")["cache_key"])
        finally:
            auto.close()
    assert len(keys) == len(cases)


@pytest.mark.parametrize("statement", [
    "We evaluated object detection in a separate study.",
    "We used the ABC validation split.",
    "Our ABC object detection model performed best on",
])
def test_named_endpoint_requires_complete_evidence(statement):
    fields = parse_fields(["abc_detection | boolean | full | Did the authors evaluate detection on ABC?"])
    raw = {"abc_detection": "Yes", "abc_detection_quote": statement}
    doc = Document(statement)
    values, errors = doc.verify(fields, raw, (0,len(statement)), "", fields)
    assert not values and errors


def test_malformed_absence_marker_requires_a_new_search(workflow, monkeypatch):
    auto, reviewer = workflow
    auto.field_specs = parse_fields(["rate | percent | abstract | Absolute accuracy"])
    auto.extraction_fields = ["rate"]
    text = "Abstract\nNo test results here.\nIntroduction\nNew text."
    replies = iter([dict(rate="Not reported", rate_quote="No test results here."),
                    dict(rate="Not reported", rate_quote="Not reported")])
    monkeypatch.setattr(auto, "_llm_call", lambda *a, **kw: (json.dumps(next(replies)), 1))
    monkeypatch.setattr(reviewer, "chat_completion_with_tokens", lambda *a, **kw: (
        json.dumps({"rate": {"value": "Not reported", "quote": "Not reported"}}), 3))
    result = auto.extract_data(text, "foo.pdf")
    assert result.api_tokens_used == 5 and result.fields["rate"] == "Not reported"


def test_percentage_context_separates_change_from_absolute_measurement():
    fields = parse_fields(["rate | percent | full | Absolute accuracy"])
    text = "We improved accuracy by 3% to reach 88% accuracy."
    for number in ("3","88"):
        raw = {"rate": number, "rate_quote": text}
        values, errors = Document(text).verify(fields, raw, (0,len(text)), "", fields)
        assert bool(errors) == (number=="3")
        assert bool(values) == (number=="88")


@pytest.mark.parametrize("empty", ["", None, "   "])
def test_adaptive_review_retries_only_empty_response_once(workflow, monkeypatch, empty):
    auto, reviewer = workflow
    calls = []

    def answer(messages, **options):
        calls.append((messages, options))
        return (empty, 13) if len(calls)==1 else ('{"supported":false}', 5)

    monkeypatch.setattr(reviewer, "chat_completion_with_tokens", answer)
    context = {}
    result, used = auto._review_call(context, "fields", "Check", {"fields": {}}, "high")
    assert used == 18 and result == {"supported": False}
    assert len(calls) == 2 and calls[0][0] == calls[1][0]
    assert calls[0][1]["enable_thinking"] and not calls[1][1]["enable_thinking"]
    assert [x["status"] for x in context["review_calls"]] == ["empty", "unresolved"]


def test_empty_retry_obeys_provider_and_retry_preferences(workflow, monkeypatch):
    auto, reviewer = workflow
    monkeypatch.setattr(reviewer, "chat_completion_with_tokens", lambda *a, **kw: ("", 7))
    for adaptive, retries, expected in [(False, 2, 1), (True, 0, 1), (True, 2, 2)]:
        auto.adaptive_reasoning, auto.max_retries = adaptive, retries
        context = {}
        result, used = auto._review_call(context, "fields", "Check", {}, "medium")
        assert not result and used == 7*expected
        assert len(context["review_calls"]) == expected


def test_review_does_not_retry_a_substantive_veto(workflow, monkeypatch):
    auto, reviewer = workflow
    monkeypatch.setattr(reviewer, "chat_completion_with_tokens", lambda *a, **kw: ('{"supported":false}', 7))
    context = {}
    result, used = auto._review_call(context, "fields", "Check", {}, "high")
    assert result == {"supported": False} and used == 7 and len(context["review_calls"]) == 1
