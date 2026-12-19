"""The grader itself, tested without any LLM."""
from statute.evaluate import grade, load_cases, report, run_eval
from statute.parser import parse_code
from statute.qa import Answer

CASE = {"id": "c", "verdict": ["probably_not"], "must_cite": ["12-1-103"],
        "mention_any": [["special event"]], "forbid": ["$25"]}


def ans(**kw):
    base = dict(question="q", status="answered", text="Probably not. Within the special event exemption.",
                verdict="probably_not", citations=[{"section": "12-1-103", "quote": "x"}])
    return Answer(**{**base, **kw})


def test_correct_answer_passes():
    assert grade(CASE, ans()) == []


def test_each_property_is_checked():
    assert any("verdict" in f for f in grade(CASE, ans(verdict="no")))
    assert any("12-1-103" in f for f in grade(CASE, ans(citations=[])))
    assert any("special event" in f for f in grade(CASE, ans(text="Probably not.")))
    assert any("$25" in f for f in grade(CASE, ans(text="Probably not. special event. $25")))


def test_errors_and_withheld_answers_fail():
    assert grade(CASE, ans(status="error", text="boom"))[0].startswith("error")
    assert grade(CASE, ans(status="unverified", problems=["bad quote"]))[0].startswith("withheld")


def test_case_file_is_well_formed():
    cases = load_cases()
    assert len({c["id"] for c in cases}) == len(cases)
    assert {c["split"] for c in cases} == {"brief", "extra"}
    for c in cases:
        assert c["question"] and c["verdict"]


def test_run_and_report():
    results = run_eval([CASE | {"question": "q", "split": "brief"}], parse_code(),
                       lambda q: ans(), runs=2, progress=lambda s: None)
    text = report(results, "fake")
    assert "Overall: 2/2 (100%)" in text and "| c | 2/2 (100%) | probably_not | - |" in text
