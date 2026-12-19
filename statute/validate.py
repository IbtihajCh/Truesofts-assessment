"""Find problems in the source data. Each check is one small function."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .parser import Code


@dataclass
class Problem:
    check: str
    severity: str   # "high" = can make an answer wrong, "medium" = limits answers, "low" = hygiene
    message: str


def dangling_refs(code: Code) -> list[Problem]:
    return [
        Problem("dangling_ref", "high",
                f"§{s.num} refers to §{r.target}, which is not in the data.")
        for s in code.all_sections() for r in s.refs if not r.resolved
    ]


def repealed_sections(code: Code) -> list[Problem]:
    return [
        Problem("repealed_with_text", "high",
                f"§{s.num} ({s.heading}) is marked repealed but still contains text "
                f"(\"{s.text}\"). It must not be presented as current law. No repeal date or replacement is given.")
        for s in code.all_sections() if s.is_repealed
    ]


def numbering_gaps(code: Code) -> list[Problem]:
    """Within each chapter, report numbers missing between the lowest and highest
    section that exists or is referenced (refs show how far the chapter should go)."""
    problems = []
    for t in code.titles:
        for c in t.chapters:
            prefix = f"{t.num}-{c.num}-"
            present = {s.num for s in c.sections}
            referenced = {r.target for s in c.sections for r in s.refs if r.target.startswith(prefix)}
            numbers = sorted(int(n[len(prefix):]) for n in present | referenced
                             if n.startswith(prefix) and n[len(prefix):].isdigit())
            if not numbers:
                continue
            missing = [f"{prefix}{n}" for n in range(numbers[0], numbers[-1] + 1)
                       if f"{prefix}{n}" not in present]
            if missing:
                problems.append(Problem(
                    "numbering_gap", "medium",
                    f"Title {t.num} chapter {c.num}: sections {', '.join('§' + m for m in missing)} "
                    f"are missing. The extract looks incomplete."))
    return problems


def implicit_status(code: Code) -> list[Problem]:
    unmarked = [s.num for s in code.all_sections() if not s.status_given]
    if not unmarked:
        return []
    return [Problem("implicit_status", "medium",
                    f"{len(unmarked)} sections have no status attribute ({', '.join('§' + n for n in unmarked)}). "
                    "The tool assumes they are in force.")]


def number_prefix_mismatch(code: Code) -> list[Problem]:
    return [
        Problem("number_mismatch", "medium",
                f"§{s.num} sits in title {s.title_num} chapter {s.chapter_num}, but its number says otherwise.")
        for s in code.all_sections()
        if not s.num.startswith(f"{s.title_num}-{s.chapter_num}-")
    ]


def duplicate_numbers(code: Code) -> list[Problem]:
    counts = Counter(s.num for s in code.all_sections())
    return [Problem("duplicate_number", "high", f"§{num} appears {n} times.")
            for num, n in counts.items() if n > 1]


def empty_sections(code: Code) -> list[Problem]:
    return [Problem("empty_section", "medium", f"§{s.num} has no text.")
            for s in code.all_sections() if not s.text]


def missing_dates(code: Code) -> list[Problem]:
    date_like = [k for k in code.root_attributes if "date" in k.lower() or "version" in k.lower()]
    if date_like:
        return []
    return [Problem("no_dates", "medium",
                    "The data has no effective date, version or 'current as of' date, so answers "
                    "cannot say as of when they hold.")]


CHECKS = [dangling_refs, repealed_sections, numbering_gaps, duplicate_numbers,
          number_prefix_mismatch, empty_sections, implicit_status, missing_dates]


def find_problems(code: Code) -> list[Problem]:
    return [p for check in CHECKS for p in check(code)]
