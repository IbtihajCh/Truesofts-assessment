"""Evaluate the assistant on a set of questions with expected properties (evals/cases.json).

Grading is plain Python, no LLM judge. A case lists what a correct answer must have:
allowed verdicts, sections it must cite, words it must mention (any one per group), and
words it must not contain. Each case runs several times, because LLM output varies.
"""
from __future__ import annotations

import json
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .parser import Code
from .qa import Answer

DEFAULT_CASES = Path(__file__).resolve().parent.parent / "evals" / "cases.json"


@dataclass
class Result:
    case_id: str
    split: str
    run: int
    answer: Answer
    failures: list[str]


def load_cases(path: str | Path = DEFAULT_CASES) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def grade(case: dict, a: Answer) -> list[str]:
    """Return the reasons this answer fails the case (empty list = pass)."""
    if a.status == "error":
        return [f"error: {a.text[:120]}"]
    if a.status == "unverified":
        return ["withheld by verifier: " + "; ".join(a.problems)[:200]]

    failures = []
    if a.verdict not in case["verdict"]:
        failures.append(f"verdict '{a.verdict}', expected {case['verdict']}")

    cited = {c["section"].replace("§", "").strip() for c in a.citations}
    for num in case.get("must_cite", []):
        if a.shown_sections and num not in a.shown_sections:
            failures.append(f"retrieval missed §{num}")
        elif num not in cited:
            failures.append(f"does not cite §{num}")

    everything = " ".join([a.text, *a.caveats, *a.depends_on]).lower()
    for group in case.get("mention_any", []):
        if not any(term.lower() in everything for term in group):
            failures.append(f"mentions none of {group}")
    for term in case.get("forbid", []):
        if term.lower() in everything:
            failures.append(f"contains forbidden '{term}'")
    return failures


def _print_now(line: str) -> None:
    print(line, flush=True)  # show progress live, even when output goes to a file


def run_eval(cases: list[dict], code: Code, ask: Callable[[str], Answer], runs: int = 3,
             progress: Callable[[str], None] = _print_now, pause: float = 0) -> list[Result]:
    results = []
    for case in cases:
        for run in range(1, runs + 1):
            time.sleep(pause)  # stay under free-tier tokens-per-minute limits
            a = ask(case["question"])
            failures = grade(case, a)
            results.append(Result(case["id"], case.get("split", ""), run, a, failures))
            progress(f"  {case['id']} run {run}: {'PASS' if not failures else 'FAIL'}")
    return results


def rate(rs: list[Result]) -> str:
    passed = sum(not r.failures for r in rs)
    return f"{passed}/{len(rs)} ({100 * passed / len(rs):.0f}%)" if rs else "n/a"


def compare_report(by_mode: dict[str, list[Result]], title: str) -> str:
    """Side-by-side pass rates for several modes (e.g. full context vs RAG) on the same cases."""
    modes = list(by_mode)
    lines = [f"# Comparison: {title}", "",
             "| Case | " + " | ".join(modes) + " |", "|---|" + "---|" * len(modes)]
    case_ids = list(dict.fromkeys(r.case_id for r in by_mode[modes[0]]))
    for cid in case_ids:
        cells = [rate([r for r in by_mode[m] if r.case_id == cid]) for m in modes]
        lines.append(f"| {cid} | " + " | ".join(cells) + " |")
    for label, keep in (("**Overall**", lambda r: True),
                        ("**Brief questions**", lambda r: r.split == "brief"),
                        ("**Extra questions**", lambda r: r.split == "extra")):
        lines.append(f"| {label} | " + " | ".join(rate([r for r in by_mode[m] if keep(r)]) for m in modes) + " |")
    errors = {m: sum(1 for r in by_mode[m] if r.failures and r.failures[0].startswith("error")) for m in modes}
    lines += ["", "Infrastructure errors (rate limits, network): "
              + ", ".join(f"{m} {n}" for m, n in errors.items())]
    return "\n".join(lines)


def report(results: list[Result], title: str) -> str:
    by_case: dict[str, list[Result]] = defaultdict(list)
    for r in results:
        by_case[r.case_id].append(r)

    errors = [r for r in results if r.failures and r.failures[0].startswith("error")]
    lines = [f"# Eval report: {title}", "",
             f"Overall: {rate(results)}",
             f"Brief questions: {rate([r for r in results if r.split == 'brief'])}",
             f"Extra questions: {rate([r for r in results if r.split == 'extra'])}",
             f"Infrastructure errors (rate limits, network): {len(errors)}", "",
             "| Case | Pass | Verdicts seen | Failures |", "|---|---|---|---|"]
    for case_id, rs in by_case.items():
        verdicts = ", ".join(sorted({r.answer.verdict or r.answer.status for r in rs}))
        fails = "; ".join(sorted({f for r in rs for f in r.failures}))[:300]
        lines.append(f"| {case_id} | {rate(rs)} | {verdicts} | {fails or '-'} |")
    return "\n".join(lines)
