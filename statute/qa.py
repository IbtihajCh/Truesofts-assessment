"""Answer questions from the parsed code, and refuse to show anything that fails verification.

Flow: build_context() -> the LLM returns JSON (conditions it checked, verdict, reasoning, citations
      with verbatim quotes) -> verify() checks it against the parsed data in plain Python ->
      answer() decides what the user sees. The opening word ("Yes.", "Probably not.") is written
      by code from the verdict, never by the model. The LLM is a parameter (see llm.py), so tests
      run without an API key.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .llm import LLM, get_llm
from .parser import Code, Section

SYSTEM_PROMPT = """You answer questions from staff at a legal publisher about a business licensing code.

Grounding rules:
- Use ONLY the sections given in the user message. Never use outside legal knowledge or guess.
- Cite every statement with its section number written like §12-1-102.
- For every citation, copy a short quote word for word from that section's text.
- State amounts and numbers exactly as written in the sections. Do not add them up or convert them.
  Every amount you mention must be in a section you cite.
- A section marked REPEALED is not current law. Never present its content as current. If it is
  relevant, say it is repealed and what it formerly said. Leave repealed sections out of answers
  to questions about other subjects.
- When a section refers to another section (written like §12-1-104), read that section too and
  include what is relevant to the question, such as fees or penalties that apply.

Reasoning, step by step, in "conditions" (fill it in before choosing the verdict):
- List each condition in the cited sections that decides the verdict for THIS asker, with the
  section it comes from. One requirement per condition: an exemption for "a vendor who does A on
  B days" gives two conditions, "does A" and "on B days".
- "term" is the word or phrase from the statute whose meaning decides the condition, copied from
  the section (for example "mobile food vendor"). Leave it empty only when a number or count alone
  decides it.
- "asker_words" are the asker's own words that the condition is applied to, copied exactly from
  the question (for example "two-day festival"). If you cannot copy any, the asker gave no facts
  about that condition: leave the condition out and name the rule in the answer instead.
- For each condition, "met" is:
  "yes" or "no" if the asker's own facts settle it. A term from the list of defined terms is settled
    by its definition. A term the asker uses themselves is settled.
  "unclear" if it uses a term that is NOT in the list of defined terms and the asker describes their
    situation in other words, so someone would have to interpret the term to apply it.
- Only list conditions the asker's facts speak to. An exception the asker gives no facts about is
  not a condition: name it in the answer instead.
- If one condition is "no" and that alone settles the verdict, leave out other conditions of the
  same rule: they cannot change the outcome.
- Questions that are not yes/no (for example "how much") usually need no conditions.

Choosing the verdict:
- "yes" / "no": every listed condition is "yes" or "no".
- "probably_yes" / "probably_not": at least one listed condition is "unclear". Use the verdict the
  answer would have if the unclear conditions were met.
- The verdict answers the question exactly as asked. If the question is "Do I need X?" and an
  exemption probably applies, the verdict is "probably_not" (you probably do not need X).
- "answer": a settled answer to a question that is not yes/no.
- "not_covered": the code provided does not address the question. Say so; never fill the gap.

Writing:
- "answer" holds the reasoning only, two to four sentences for a busy professional. Do not start it
  with Yes, No, Probably or Not covered: the verdict is shown separately.
- "caveats" holds other limits worth knowing that do not change the verdict (for example a missing
  section)."""

VERDICT_LABEL = {
    "yes": "Yes.",
    "no": "No.",
    "probably_yes": "Probably yes.",
    "probably_not": "Probably not.",
    "answer": "",
    "not_covered": "Not covered by the code provided.",
}


def status_label(s: Section) -> str:
    if s.is_repealed:
        return "REPEALED - NOT CURRENT LAW"
    return s.status if s.status_given else "in force - assumed, no status in the data"


def defined_terms(code: Code) -> list[tuple[str, str]]:
    """Terms in quotes inside definitions sections, e.g. ("Mobile food vendor", "12-1-101")."""
    return [(term, s.num) for s in code.all_sections()
            if "definition" in s.heading.lower() and not s.is_repealed
            for term in re.findall(r'"([^"]+)"', s.text)]


def source_line(code: Code) -> str:
    """Describe the source from the XML, e.g. "Northfield code, Title 12 Chapter 1 (undated extract)"."""
    parts = ", ".join(f"Title {t.num} Chapter {c.num}" for t in code.titles for c in t.chapters)
    date = next((v for k, v in code.root_attributes.items() if "date" in k.lower()), "")
    return f"{code.jurisdiction} code, {parts} " + (f"(effective {date})" if date else "(undated extract)")


def build_context(code: Code, only: list[Section] | None = None) -> str:
    """Render sections as text for the prompt: all of them ("full" mode) or only the retrieved
    ones ("rag" mode)."""
    keep = {s.num for s in (only if only is not None else code.all_sections())}
    lines = [f"Source: {source_line(code)}."]
    terms = defined_terms(code)
    lines.append("Defined terms (every other term is undefined): "
                 + ("; ".join(f'"{t}" (§{n})' for t, n in terms) if terms else "none") + ".")
    if only is not None:
        lines.append("Only the sections retrieved for this question are shown. If they do not "
                     "answer it, the verdict is not_covered.")
        if not keep:
            lines.append("\nNo section matched this question.")
    for t in code.titles:
        for c in t.chapters:
            shown = [s for s in c.sections if s.num in keep]
            if shown:
                lines.append(f"\nTitle {t.num} {t.name} > Chapter {c.num} {c.name}")
            for s in shown:
                lines.append(f"[§{s.num}] {s.heading} (status: {status_label(s)})\n{s.text}")
    for s in code.all_sections():
        for r in s.refs:
            if s.num in keep and not r.resolved:
                lines.append(f"\nNOTE: §{s.num} refers to §{r.target}, which is NOT IN THE DATA.")
    return "\n".join(lines)


def context_for(question: str, code: Code, mode: str) -> tuple[str, list[str]]:
    """Return (prompt context, section numbers shown) for mode "full" or "rag"."""
    if mode == "full":
        return build_context(code), [s.num for s in code.all_sections()]
    if mode == "rag":
        from .retrieve import retrieve
        found = retrieve(question, code)
        return build_context(code, only=found), [s.num for s in found]
    raise ValueError(f"Unknown mode '{mode}'. Use full or rag.")


# ---------- verification: plain Python, no LLM ----------

def _norm(text: str) -> str:
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'")
    return " ".join(text.split())


SECTION_RE = re.compile(r"\b\d+-\d+-\d+\b")
MONEY_RE = re.compile(r"\$\s?\d+(?:,\d{3})*(?:\.\d+)?")  # $40, $1,500, $12.50
# "No, you do not..." / "Yes." / "Probably not," / "Not covered." but not "No current fee is set".
VERDICT_WORD_RE = re.compile(r"^\W*(yes|no|probably(?: not| yes)?|not covered)\s*[,.!:;\-\u2014]",
                             re.IGNORECASE)


def _plain(text: str) -> str:
    """Lowercase, one space, plain hyphens, no trailing plural 's' per word: for term matching."""
    text = re.sub(r"[\u2010-\u2015]", "-", text.lower())
    return " ".join(w[:-1] if w.endswith("s") and len(w) > 3 else w for w in re.findall(r"[a-z0-9-]+", text))


def verify(result: dict, code: Code, question: str = "") -> list[str]:
    """Return a list of reasons the LLM result cannot be trusted (empty list = passes)."""
    problems = []
    cited: list[Section] = []
    verdict = result["verdict"]
    conditions = result.get("conditions", [])
    unclear = [c["condition"] for c in conditions if c["met"] == "unclear"]

    # 1. Citations are real.
    for c in result.get("citations", []):
        num = c["section"].replace("§", "").strip()
        section = code.section(num)
        if section is None:
            problems.append(f"Cites §{num}, which does not exist in the data.")
            continue
        cited.append(section)
        if _norm(c["quote"]) not in _norm(section.text):
            problems.append(f"Quote attributed to §{num} is not in that section: \"{c['quote']}\".")

    if verdict != "not_covered" and not cited:
        problems.append("Gives a verdict but cites no valid section.")

    # 2. Repealed law is never current law.
    shown_text = " ".join([result.get("answer", "")] + result.get("caveats", []) + unclear)
    shown_text = re.sub(r"[\u2010-\u2015]", "-", shown_text)  # 12‑1‑102 (odd hyphens) -> 12-1-102
    for section in cited:
        if section.is_repealed and "repeal" not in shown_text.lower():
            problems.append(f"Relies on §{section.num}, which is repealed, without saying so.")
    if cited and all(s.is_repealed for s in cited) and verdict in ("yes", "probably_yes", "answer"):
        problems.append("Every cited section is repealed, so the code does not answer this "
                        "affirmatively: use not_covered (or no).")

    # 3. Nothing invented: section numbers and amounts must come from the data.
    known = {s.num for s in code.all_sections()}
    dangling = {r.target for s in code.all_sections() for r in s.refs if not r.resolved}
    for num in set(SECTION_RE.findall(shown_text)):
        if num not in known and num not in dangling:
            problems.append(f"Mentions §{num}, which is not in the data.")

    cited_text = _norm(" ".join(s.text for s in cited)).replace(",", "")
    for amount in set(MONEY_RE.findall(shown_text)):
        plain = amount.replace(" ", "").replace(",", "")
        if plain not in cited_text:
            fixes = [f'{{"section": "{s.num}", "quote": "{sentence}"}}'
                     for s in code.all_sections() if not s.is_repealed
                     for sentence in re.split(r"(?<=\.)\s+", s.text) if plain in sentence.replace(",", "")]
            hint = (f"to keep it, add the citation {' or '.join(fixes)}" if fixes
                    else "no section in force contains it")
            problems.append(f"States {amount}, which no cited section contains ({hint}; "
                            "otherwise leave the amount out).")

    # 4. The reasoning is grounded on both sides: in the statute and in the asker's own words.
    for c in conditions:
        if code.section(c["section"].replace("§", "").strip()) is None:
            problems.append(f"Condition \"{c['condition']}\" points to §{c['section']}, which does not exist.")
        words = c.get("asker_words", "").strip(" \"'")
        if question and (not words or _norm(words).lower() not in _norm(question).lower()):
            problems.append(
                f"Condition \"{c['condition']}\" must quote the asker's own words exactly in "
                f"asker_words (got \"{words}\"). If the question has no words about it, the asker gave "
                "no facts about this condition: remove it and name the rule in the answer instead.")

    # 5. The verdict is consistent with the model's own conditions.
    if unclear and verdict in ("yes", "no"):
        problems.append(f"These conditions are marked unclear: {'; '.join(unclear)}. So the verdict "
                        f"must be probably_yes or probably_not, not '{verdict}'.")
    if verdict in ("probably_yes", "probably_not") and not unclear:
        problems.append(f"Verdict '{verdict}' needs at least one condition marked unclear.")
    if VERDICT_WORD_RE.match(result.get("answer", "")):
        problems.append("The answer text starts with a verdict word. Start with the reasoning; "
                        "the verdict field supplies the opening.")

    return problems


def review(result: dict, code: Code, question: str) -> list[str]:
    """Soft checks on judgment, sent back to the model once. Unlike verify(), the model may keep
    its choice on the second attempt, as long as it explains it in "why"."""
    notes = []
    defined = {_plain(t) for t, _ in defined_terms(code)}
    for c in result.get("conditions", []):
        term = _plain(c.get("term", ""))
        key_words = [w for w in term.split() if len(w) > 3]
        asker_used_it = any(w in _plain(c.get("asker_words") or question) for w in key_words) or not key_words
        if term and c["met"] != "unclear" and term not in defined and not asker_used_it:
            notes.append(
                f"Please reconsider condition \"{c['condition']}\" (marked '{c['met']}'): its term "
                f"\"{c['term']}\" is not a defined term and the asker did not use it. If applying it to "
                "the asker's words needs interpretation, mark it 'unclear'. If the asker's words plainly "
                "fall within its ordinary meaning, keep your choice and say why in \"why\".")
    return notes


# ---------- what the user sees ----------

@dataclass
class Answer:
    question: str
    status: str                  # "answered" | "not_in_code" | "unverified" | "error"
    text: str
    verdict: str = ""
    depends_on: list[str] = field(default_factory=list)      # conditions marked "unclear"
    conditions: list[dict] = field(default_factory=list)     # the model's step-by-step reasoning
    citations: list[dict] = field(default_factory=list)
    caveats: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    shown_sections: list[str] = field(default_factory=list)  # what the model was given


def answer(question: str, code: Code, llm: LLM | None = None, mode: str = "full") -> Answer:
    llm = llm or get_llm()
    context, shown = context_for(question, code, mode)
    user = f"{context}\n\nQuestion: {question}"
    try:
        result = llm(SYSTEM_PROMPT, user)
        problems = verify(result, code, question)
        notes = review(result, code, question)
        if problems or notes:  # one retry, telling the model exactly what to fix or reconsider
            feedback = "\n".join(f"- {p}" for p in problems + notes)
            result = llm(SYSTEM_PROMPT, f"{user}\n\nYour previous reply:\n{json.dumps(result)}\n\n"
                                        f"It needs another look:\n{feedback}\n"
                                        "Answer again, following every rule.")
            problems = verify(result, code, question)  # hard checks must pass; soft ones were advice
    except Exception as exc:  # network, auth, refusal, bad JSON: never show a guess
        return Answer(question, "error", f"No answer: the model call failed ({exc}).",
                      shown_sections=shown)

    if problems:
        nearby = sorted({c["section"].replace("§", "").strip() for c in result.get("citations", [])}
                        & {s.num for s in code.all_sections()})
        hint = f" Sections that may be relevant: {', '.join('§' + n for n in nearby)}." if nearby else ""
        return Answer(question, "unverified",
                      "I could not produce an answer that checks out against the code, "
                      "so none is shown." + hint, problems=problems, shown_sections=shown)

    verdict = result["verdict"]
    unclear = [c["condition"] for c in result.get("conditions", []) if c["met"] == "unclear"]
    text = f"{VERDICT_LABEL[verdict]} {result['answer']}".strip()
    if unclear:
        text += " It depends on: " + "; ".join(unclear) + " (the code does not settle this)."
    status = "not_in_code" if verdict == "not_covered" else "answered"
    return Answer(question, status, text, verdict, unclear, result.get("conditions", []),
                  result["citations"], result["caveats"], shown_sections=shown)
