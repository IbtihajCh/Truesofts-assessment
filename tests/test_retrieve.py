"""Retrieval for RAG mode: no LLM needed."""
from statute.evaluate import grade
from statute.parser import parse_code
from statute.qa import Answer, answer, context_for
from statute.retrieve import retrieve, stem

CODE = parse_code()


def nums(question):
    return [s.num for s in retrieve(question, CODE)]


def test_stemming_joins_word_forms():
    assert stem("operates") == stem("operating") == stem("operate")
    assert stem("licenses") == stem("license")


def test_exemption_travels_with_the_license_rule():
    found = nums("I only sell at a two-day festival once a year. Do I need a license?")
    assert {"12-1-102", "12-1-103"} <= set(found)


def test_cross_references_and_definitions_are_pulled_in():
    found = nums("Do I need a license to run a food cart?")
    assert "12-1-101" in found          # definitions always come along
    assert "12-1-104" in found          # §12-1-102 refers to the fees section


def test_repealed_section_is_retrieved_and_labelled():
    context, shown = context_for("How much is a temporary permit?", CODE, "rag")
    assert "12-1-105" in shown and "REPEALED - NOT CURRENT LAW" in context


def test_missing_section_note_only_when_its_source_is_shown():
    context, shown = context_for("How do I appeal a fine?", CODE, "rag")
    assert "12-1-106" in shown and "§12-1-109, which is NOT IN THE DATA" in context


def test_no_match_gives_empty_context():
    context, shown = context_for("zzz qqq", CODE, "rag")
    assert shown == [] and "No section matched" in context


def test_rag_answer_records_what_the_model_saw():
    reply = {"verdict": "not_covered", "answer": "Nothing covers it.",
             "citations": [], "caveats": []}
    a = answer("What hours can a food vendor operate?", CODE, llm=lambda s, u: reply, mode="rag")
    assert a.shown_sections and "12-1-105" not in a.shown_sections


def test_grader_separates_retrieval_misses_from_citation_misses():
    case = {"verdict": ["yes"], "must_cite": ["12-1-106"]}
    a = Answer("q", "answered", "Yes.", "yes", shown_sections=["12-1-101", "12-1-102"])
    assert grade(case, a) == ["retrieval missed §12-1-106"]
