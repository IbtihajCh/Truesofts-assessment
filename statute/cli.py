"""Command line: python -m statute {dump,report,context,ask,eval}"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .parser import DEFAULT_XML, parse_code
from .llm import PROVIDERS, get_llm, model_name, provider_name
from .evaluate import DEFAULT_CASES, compare_report, load_cases, report, run_eval
from .qa import Answer, answer, context_for

MODE_LABEL = {"full": "Full context", "rag": "RAG (BM25 + cross-refs)"}
from .validate import find_problems

BRIEF_QUESTIONS = [
    "Do I need a license to run a food cart?",
    "I only sell at a two-day festival once a year. Do I need a license?",
    "How much is a temporary permit?",
    "What hours can a food vendor operate?",
]

STATUS_LABEL = {
    "answered": "ANSWERED (citations verified)",
    "not_in_code": "NOT COVERED BY THE CODE PROVIDED",
    "unverified": "NO ANSWER: failed verification",
    "error": "NO ANSWER: error",
}


def format_answer(a: Answer) -> str:
    lines = [f"Q: {a.question}", f"Status: {STATUS_LABEL[a.status]}", "", a.text]
    if a.citations:
        lines += ["", "Sources:"] + [f'  §{c["section"].lstrip("§")}: "{c["quote"]}"' for c in a.citations]
    if a.caveats:
        lines += ["", "Caveats:"] + [f"  - {c}" for c in a.caveats]
    if a.problems:
        lines += ["", "Why it was withheld:"] + [f"  - {p}" for p in a.problems]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m statute")
    parser.add_argument("--xml", default=str(DEFAULT_XML), help="statute XML file")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dump", help="print the parsed code as JSON")
    sub.add_parser("report", help="list problems found in the source data")
    ctx = sub.add_parser("context", help="print exactly what the model is given")
    ctx.add_argument("--mode", choices=["full", "rag"], default="full")
    ctx.add_argument("--question", default="", help="question to retrieve for (rag mode)")
    ask = sub.add_parser("ask", help="answer a question")
    ask.add_argument("question", nargs="?", help="the question (omit with --brief)")
    ask.add_argument("--brief", action="store_true", help="answer the 4 questions from the brief")
    ask.add_argument("--json", action="store_true", help="print JSON instead of text")
    ask.add_argument("--save", help="also write the output to this file")
    ask.add_argument("--provider", choices=[*PROVIDERS, "claude"],
                     help="LLM to use (default: $STATUTE_PROVIDER or groq)")
    ask.add_argument("--mode", choices=["full", "rag", "both"], default="full",
                     help="full: whole code in the prompt; rag: retrieved sections only; both: side by side")
    ev = sub.add_parser("eval", help="grade the assistant on evals/cases.json")
    ev.add_argument("--mode", choices=["full", "rag", "both"], default="full",
                    help="both: grade full context and RAG on the same cases and compare")
    ev.add_argument("--runs", type=int, default=3, help="times to ask each question (default 3)")
    ev.add_argument("--cases", default=str(DEFAULT_CASES), help="eval cases JSON file")
    ev.add_argument("--only", help="run only cases whose id contains this text")
    ev.add_argument("--save", help="write the report (markdown) to this file")
    ev.add_argument("--pause", type=float, default=5,
                    help="seconds between questions, for free-tier rate limits (default 5)")
    ev.add_argument("--provider", choices=[*PROVIDERS, "claude"],
                    help="LLM to use (default: $STATUTE_PROVIDER or groq)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # so "§" prints correctly on Windows

    code = parse_code(Path(args.xml))

    if args.cmd == "dump":
        print(code.to_json())
    elif args.cmd == "report":
        problems = find_problems(code)
        print(f"{len(problems)} problems found in {args.xml}:\n")
        for p in problems:
            print(f"[{p.severity.upper():6}] {p.check}: {p.message}")
    elif args.cmd == "context":
        print(context_for(args.question, code, args.mode)[0])
    elif args.cmd == "ask":
        questions = BRIEF_QUESTIONS if args.brief else [args.question]
        if not questions[0]:
            parser.error("give a question or --brief")
        provider = provider_name(args.provider)
        llm = get_llm(provider)
        modes = ["full", "rag"] if args.mode == "both" else [args.mode]
        answers = [answer(q, code, llm=llm, mode=m) for q in questions for m in modes]
        if args.json:
            out = json.dumps([asdict(a) | {"mode": m} for a, m in zip(answers, modes * len(questions))],
                             indent=2)
        else:
            footer = (f"\n\nModel: {model_name(provider)} via {provider}. Mode: {args.mode}. "
                      f"Source: {code.jurisdiction} code, Title 12 Chapter 1 (undated extract). "
                      "Research aid, not legal advice.")
            blocks = [(f"[{MODE_LABEL[m]}]\n" if len(modes) > 1 else "") + format_answer(a)
                      for a, m in zip(answers, modes * len(questions))]
            out = ("\n\n" + "-" * 70 + "\n\n").join(blocks) + footer
        print(out)
        if args.save and any(a.status in ("error", "unverified") for a in answers):
            print(f"\nNot saved to {args.save}: some answers failed or were withheld. Run again.")
        elif args.save:
            Path(args.save).parent.mkdir(parents=True, exist_ok=True)
            Path(args.save).write_text(out + "\n", encoding="utf-8")
    elif args.cmd == "eval":
        provider = provider_name(args.provider)
        llm = get_llm(provider)
        cases = [c for c in load_cases(args.cases) if not args.only or args.only in c["id"]]
        modes = ["full", "rag"] if args.mode == "both" else [args.mode]
        title = f"{model_name(provider)} via {provider}, {args.runs} runs per case"
        by_mode = {}
        for m in modes:
            print(f"Running {len(cases)} cases x {args.runs} runs, mode {m}, on {title}")
            by_mode[MODE_LABEL[m]] = run_eval(
                cases, code, lambda q, m=m: answer(q, code, llm=llm, mode=m),
                runs=args.runs, pause=args.pause)
        parts = [report(rs, f"{label}, {title}") for label, rs in by_mode.items()]
        if len(modes) > 1:
            parts.insert(0, compare_report(by_mode, title))
        text = "\n\n".join(parts)
        print("\n" + text)
        if args.save:
            Path(args.save).parent.mkdir(parents=True, exist_ok=True)
            Path(args.save).write_text(text + "\n", encoding="utf-8")
            raw = [{"mode": label, "case": r.case_id, "run": r.run, "failures": r.failures,
                    "answer": asdict(r.answer)} for label, rs in by_mode.items() for r in rs]
            Path(args.save).with_suffix(".json").write_text(json.dumps(raw, indent=2), encoding="utf-8")
