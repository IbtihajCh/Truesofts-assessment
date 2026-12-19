"""The verifier is what makes answers trustworthy, so it is tested with fake LLM replies."""
from statute.parser import parse_code
from statute.qa import answer, build_context

CODE = parse_code()


def fake_llm(reply):
    return lambda system, user: reply


Q = "I run a food cart and sell at a two-day festival once a year. Do I need a license?"


def ask(reply):
    return answer(Q, CODE, llm=fake_llm(reply))


GOOD = {
    "conditions": [{"condition": "sells food from a cart", "section": "12-1-101", "term": "cart",
                    "asker_words": "food cart", "met": "yes", "why": "the asker runs a food cart"}],
    "verdict": "yes",
    "answer": "A food cart seller is a mobile food vendor (§12-1-101) and needs a license "
              "(§12-1-102). The annual fee is $150 (§12-1-104).",
    "citations": [
        {"section": "12-1-101", "quote": "sells food from a vehicle or cart"},
        {"section": "§12-1-102", "quote": "shall obtain a license before operating"},
        {"section": "12-1-104", "quote": "The annual license fee is $150."},
    ],
    "caveats": [],
}

UNCLEAR = {"condition": "the festival is a special event", "section": "12-1-103", "term": "special events",
           "asker_words": "two-day festival", "met": "unclear", "why": "special event is not a defined term"}
HEDGED = {
    "conditions": [UNCLEAR,
                   {"condition": "three or fewer days per calendar year", "section": "12-1-103", "term": "",
                    "asker_words": "two-day festival once a year", "met": "yes", "why": "two days"}],
    "verdict": "probably_not",
    "answer": "Two days a year is within the exemption for special events (§12-1-103).",
    "citations": [{"section": "12-1-103", "quote": "three or fewer days per calendar year"}],
    "caveats": [],
}


def test_good_answer_is_shown_with_the_opening_written_by_code():
    a = ask(GOOD)
    assert a.status == "answered" and a.problems == []
    assert a.text.startswith("Yes. A food cart seller")


def test_hedged_answer_opens_with_probably_not_and_says_what_it_depends_on():
    a = ask(HEDGED)
    assert a.status == "answered" and a.verdict == "probably_not"
    assert a.text.startswith("Probably not. ") and "It depends on: the festival is a special event" in a.text
    assert a.depends_on == ["the festival is a special event"]


def test_flat_verdict_with_an_unclear_condition_is_withheld():
    a = ask({**HEDGED, "verdict": "no"})
    assert a.status == "unverified" and any("probably_yes or probably_not" in p for p in a.problems)


def test_amount_feedback_gives_the_exact_citation_to_add():
    a = ask({**GOOD, "answer": GOOD["answer"] + " Operating without one risks up to $500 per day."})
    assert a.status == "unverified"
    assert any('"section": "12-1-106"' in p and "up to $500 per day." in p for p in a.problems)


def test_hedged_verdict_without_an_unclear_condition_is_withheld():
    a = ask({**HEDGED, "conditions": HEDGED["conditions"][1:]})
    assert a.status == "unverified" and any("marked unclear" in p for p in a.problems)


FESTIVAL_Q = "I only sell at a two-day festival once a year. Do I need a license?"


def test_undefined_term_the_asker_did_not_use_is_sent_back_for_review():
    first = {**HEDGED, "verdict": "no",
             "conditions": [{**UNCLEAR, "term": "special events", "met": "yes"}]}
    prompts = []

    def llm(system, user):
        prompts.append(user)
        return first if len(prompts) == 1 else HEDGED

    a = answer(FESTIVAL_Q, CODE, llm=llm)
    assert len(prompts) == 2 and "Please reconsider" in prompts[1] and '"special events"' in prompts[1]
    assert a.status == "answered" and a.verdict == "probably_not"


def test_after_review_the_model_may_keep_its_judgment():
    truck = {**GOOD, "conditions": [{"condition": "sells from a vehicle", "section": "12-1-101", "asker_words": "food truck",
                                     "term": "vehicle", "met": "yes", "why": "a truck is a vehicle"}]}
    calls = []
    a = answer("Do I need a license to operate a food truck?", CODE,
               llm=lambda s, u: calls.append(u) or truck)
    assert len(calls) == 2 and a.status == "answered" and a.verdict == "yes"


def test_undefined_term_the_asker_used_themselves_needs_no_review():
    reply = {**HEDGED, "verdict": "no",
             "conditions": [{**UNCLEAR, "term": "special events", "asker_words": "special events", "met": "no"}]}
    calls = []
    a = answer("I sell at special events on five days a year. Am I exempt?", CODE,
               llm=lambda s, u: calls.append(u) or reply)
    assert a.status == "answered" and len(calls) == 1


def test_defined_terms_and_words_the_asker_used_are_settled():
    reply = {**GOOD, "conditions": [
        {"condition": "is a mobile food vendor", "section": "12-1-101", "term": "Mobile food vendors",
         "asker_words": "run a food cart", "met": "yes", "why": ""},
        {"condition": "sells from a vehicle or cart", "section": "12-1-101", "term": "vehicle or cart",
         "asker_words": "food cart", "met": "yes", "why": ""}]}
    a = answer("Do I need a license to run a food cart?", CODE, llm=fake_llm(reply))
    assert a.status == "answered"


def test_odd_hyphens_cannot_sneak_an_invented_section_past_the_check():
    a = ask({**GOOD, "caveats": ["See §12\u20111\u2011120."]})
    assert a.status == "unverified" and any("12-1-120" in p for p in a.problems)


def test_condition_without_the_askers_own_words_is_withheld():
    invented = {"condition": "operates at special events on three or fewer days", "section": "12-1-103",
                "term": "special events", "asker_words": "", "met": "unclear", "why": "not stated"}
    a = answer("Do I need a license to run a food cart?", CODE,
               llm=fake_llm({**GOOD, "verdict": "probably_yes", "conditions": GOOD["conditions"] + [invented]}))
    assert a.status == "unverified" and any("quote the asker's own words" in p for p in a.problems)


def test_asker_words_must_really_be_in_the_question():
    made_up = {**GOOD["conditions"][0], "asker_words": "only on weekends"}
    a = ask({**GOOD, "conditions": [made_up]})
    assert a.status == "unverified" and any("only on weekends" in p for p in a.problems)


def test_condition_pointing_to_a_missing_section_is_withheld():
    a = ask({**GOOD, "conditions": [{**UNCLEAR, "section": "12-1-120", "met": "yes"}]})
    assert a.status == "unverified" and any("12-1-120" in p for p in a.problems)


def test_context_lists_defined_terms_from_the_data():
    assert 'Defined terms (every other term is undefined): "Mobile food vendor" (§12-1-101).' in build_context(CODE)


def test_answer_text_starting_with_a_verdict_word_is_withheld():
    a = ask({**GOOD, "answer": "Yes, you need one. " + GOOD["answer"]})
    assert a.status == "unverified" and any("starts with a verdict word" in p for p in a.problems)


def test_reasoning_that_merely_begins_with_no_is_allowed():
    a = ask({**GOOD, "verdict": "answer", "answer": "No late fee applies unless renewal is late; the fee is $150 (§12-1-104)."})
    assert a.status == "answered"


def test_invented_section_is_withheld():
    a = ask({**GOOD, "citations": GOOD["citations"] + [{"section": "12-1-107", "quote": "x"}]})
    assert a.status == "unverified" and "12-1-107" in a.problems[0]


def test_quote_not_in_section_is_withheld():
    a = ask({**GOOD, "citations": [{"section": "12-1-102", "quote": "must get a permit"}]})
    assert a.status == "unverified"


def test_repealed_section_as_current_law_is_withheld():
    a = ask({"verdict": "answer", "answer": "A temporary permit costs $25 (§12-1-105).",
             "citations": [{"section": "12-1-105", "quote": "A temporary permit costs $25."}],
             "caveats": []})
    assert a.status == "unverified" and any("repealed" in p for p in a.problems)


def test_affirmative_answer_resting_only_on_repealed_law_is_withheld():
    a = ask({"verdict": "answer",
             "answer": "§12-1-105 is repealed. It formerly said a permit costs $25.",
             "citations": [{"section": "12-1-105", "quote": "A temporary permit costs $25."}],
             "caveats": []})
    assert a.status == "unverified" and any("not_covered" in p for p in a.problems)


def test_repealed_section_reported_as_not_covered_is_allowed():
    a = ask({"verdict": "not_covered",
             "answer": "No current fee is set. §12-1-105 is repealed; it formerly said $25.",
             "citations": [{"section": "12-1-105", "quote": "A temporary permit costs $25."}],
             "caveats": []})
    assert a.status == "not_in_code" and a.text.startswith("Not covered by the code provided.")


def test_amount_not_in_cited_sections_is_withheld():
    a = ask({**GOOD, "answer": GOOD["answer"] + " Total with late renewal: $190."})
    assert a.status == "unverified" and any("$190" in p for p in a.problems)


def test_mentioning_a_section_that_does_not_exist_is_withheld():
    a = ask({**GOOD, "caveats": ["See also §12-1-120."]})
    assert a.status == "unverified"


def test_mentioning_the_missing_appeals_section_is_allowed():
    a = ask({**GOOD, "caveats": ["Appeals follow §12-1-109, which is not in the data."]})
    assert a.status == "answered"


def test_verdict_without_citations_is_withheld():
    a = ask({**GOOD, "citations": []})
    assert a.status == "unverified"


def test_not_covered_passes_through():
    a = ask({"verdict": "not_covered",
             "answer": "None of the sections mention operating hours.", "citations": [], "caveats": []})
    assert a.status == "not_in_code"


def test_failed_check_gets_one_retry_with_feedback():
    prompts = []

    def llm(system, user):
        prompts.append(user)
        return {**HEDGED, "verdict": "no"} if len(prompts) == 1 else HEDGED

    a = answer(Q, CODE, llm=llm)
    assert a.status == "answered" and a.verdict == "probably_not" and len(prompts) == 2
    assert "needs another look" in prompts[1] and "probably_not" in prompts[1]


def test_still_withheld_if_the_retry_also_fails():
    calls = []
    bad = {**GOOD, "citations": [{"section": "12-1-102", "quote": "made up"}]}
    a = answer(Q, CODE, llm=lambda s, u: calls.append(1) or bad)
    assert a.status == "unverified" and len(calls) == 2


def test_money_pattern_ignores_trailing_punctuation():
    a = ask({**GOOD, "answer": GOOD["answer"] + " Fees: $150, then more."})
    assert a.status == "answered"


def test_model_failure_never_shows_a_guess():
    def broken(system, user):
        raise RuntimeError("no credentials")
    a = answer(Q, CODE, llm=broken)
    assert a.status == "error" and "no credentials" in a.text


def test_context_labels_repealed_and_missing_sections():
    ctx = build_context(CODE)
    assert "[§12-1-105] Temporary permits (status: REPEALED - NOT CURRENT LAW)" in ctx
    assert "§12-1-109, which is NOT IN THE DATA" in ctx


def test_source_line_comes_from_the_xml():
    from statute.qa import source_line
    assert source_line(parse_code()) == "Northfield code, Title 12 Chapter 1 (undated extract)"
    dated = parse_code('<code state="X" effective_date="2026-01-01"><title num="3" name="T">'
                       '<chapter num="2" name="C"><section num="3-2-1" heading="H">Text.</section>'
                       '</chapter></title></code>')
    assert source_line(dated) == "X code, Title 3 Chapter 2 (effective 2026-01-01)"
