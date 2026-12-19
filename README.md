# Statute assistant

Answers staff questions about the Northfield business licensing code (Title 12, Chapter 1,
Food Vendors). It answers **only from the code**, **cites section numbers with exact quotes**,
and **withholds any answer it cannot verify**.

## Run it

Needs Python 3.10+. The free providers use only the standard library.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Pick one LLM provider. All of them get the same prompt and the same verification.

| Provider | Cost | Setup |
|---|---|---|
| `gemini` | Free tier, no card needed | Create a key at aistudio.google.com, then `$env:GEMINI_API_KEY = "<key>"` and `$env:STATUTE_PROVIDER = "gemini"` |
| `groq` (default) | Free tier, no card needed | Create a key at console.groq.com, then `$env:GROQ_API_KEY = "<key>"` |
| `openrouter` | Free models (IDs ending `:free`), no card needed | Create a key at openrouter.ai, then `$env:OPENROUTER_API_KEY = "<key>"` and `$env:STATUTE_PROVIDER = "openrouter"`. The default `openrouter/free` picks a free model at random, so set `STATUTE_MODEL` to one specific `:free` model for consistent output. |
| `ollama` | Free, runs offline on your machine | Install Ollama, run `ollama pull qwen2.5:7b`, then `$env:STATUTE_PROVIDER = "ollama"` |
| `claude` | Paid | `pip install anthropic`, sign in with `ant auth login` or set `ANTHROPIC_API_KEY`, then `$env:STATUTE_PROVIDER = "claude"` |

Free tiers have rate limits, and Google may use free-tier prompts to improve its products.
That's fine for this fictional data, but not for confidential client text. Model names
change over time: set `STATUTE_MODEL` if a default model is no longer offered.

```powershell
python -m statute ask --brief --save outputs/answers.md   # the 4 questions from the brief
python -m statute ask "What is the fine for operating without a license?"
python -m statute ask --json "How much is a temporary permit?"
python -m statute ask --mode both "Do I need a license to run a food cart?"   # full context vs RAG
python -m statute report      # problems found in the source data
python -m statute dump        # the parsed code as JSON (hierarchy + cross-references)
python -m statute context     # exactly what the model is given
python -m statute context --mode rag --question "How do I appeal a fine?"   # what RAG retrieves
python -m statute eval --mode both --runs 2 --save evals/reports/run.md     # graded eval
python -m pytest              # 60 tests, no API key needed
```

Options: `--xml path\to\other.xml` points any command at another file. `--provider` or
`STATUTE_PROVIDER` picks the LLM. `STATUTE_MODEL` overrides the model (defaults:
`gemini-flash-latest`, `openai/gpt-oss-120b`, `qwen2.5:7b`, `openrouter/free`, `claude-opus-5-5`).

## How it works

```
data/northfield_code.xml
   │  parser.py     XML → Code > Title > Chapter > Section, with refs marked resolved/unresolved
   ├─ validate.py   data checks → `report`
   ├─ retrieve.py   RAG mode only: BM25 keyword search + definitions + cross-references
   └─ qa.py         context → LLM returns JSON → verify() + review() → what the user sees
      llm.py        providers: Gemini / Groq / OpenRouter / Ollama (one OpenAI-compatible call) or Claude
      evaluate.py   graded eval on evals/cases.json, one mode or both side by side
      cli.py        dump | report | context | ask | eval
```

**Two ways to build the context (`--mode`).** The submitted system is **full context**: it is
the default and produced `outputs/answers.md`. RAG is built and tested as the path to a full code.
- `full` (default): all six sections go in the prompt. Nothing can be missed by a search step.
- `rag`: BM25 picks the best-matching sections, then adds their neighbours: the definitions, the
  sections they refer to, and the sections that refer to them (so the §12-1-103 exemption always
  travels with the §12-1-102 license rule). This is the shape a full code would need.
- `both` runs the two side by side, in `ask` and in `eval`.

**What the model gets.** Every section has its status. Repealed sections are labelled
`REPEALED - NOT CURRENT LAW`. References to missing sections are labelled `NOT IN THE DATA`.
The list of defined terms is read from the Definitions section, so the model knows that every
other term (such as "special event") is undefined.

**What the model returns** (a JSON schema where the provider supports one, and a shape check in
`llm.check_shape` for all of them):
- `conditions`: its reasoning, one requirement at a time. Each condition names the section, the
  statute **term** it turns on, the **asker's own words** it is applied to, and whether those words
  meet it (`yes` / `no` / `unclear`).
- `verdict`: `yes`, `no`, `probably_yes`, `probably_not`, `answer` (a non-yes/no question) or
  `not_covered`.
- `answer` (the reasoning), `citations` (section + verbatim quote) and `caveats`.

**The opening word is written by code, not the model.** "Yes.", "Probably not." or "Not covered by
the code provided." comes from the verdict, and "It depends on: …" lists the unclear conditions.
Nothing in Python knows any statute answer: the eval file holds the expectations, the tool doesn't.

**Hard guardrails (`qa.verify`): an answer that fails any of these is not shown.**
1. Every cited section exists, and every quote appears word for word in it.
2. A verdict cites at least one valid section.
3. A repealed section is relied on only if the answer says it is repealed, and an affirmative
   answer can't rest on repealed law alone.
4. Every section number mentioned exists (or is a known missing reference such as §12-1-109),
   including numbers written with unusual hyphen characters.
5. Every dollar amount appears in a cited section.
6. Every condition quotes the asker's own words verbatim, so the model can't invent facts the
   asker never gave.
7. The verdict matches the conditions: any `unclear` condition means `probably_…`, and a
   `probably_…` verdict needs an `unclear` condition.

**Soft guardrail (`qa.review`): judgment is sent back once for a second look.** If a condition
treats an undefined term as met, but the asker never used that term, the model is asked to
reconsider. It may keep its choice if the asker's words plainly fall within the term's ordinary
meaning ("food truck" is a vehicle), or mark it `unclear` ("festival" vs "special event").

**One retry.** If anything fails, the model gets one second attempt, with its previous reply and
the exact problems. For an uncited amount, that includes the citation to add, copied from the data.
Hard checks must then pass, or the answer is withheld with the reasons.

**Why a small free model is still safe.** A weaker model can't make the tool say something false.
It can only make the tool withhold more often, because every answer must pass the hard checks.

The outcome is one of `answered`, `not_in_code` (an honest "the code doesn't cover this"),
`unverified` (withheld, with the reasons), or `error` (for example, no credentials). The tool never guesses.

## Eval

`evals/cases.json` holds 13 questions: the 4 from the brief plus 9 extra ones that test traps
(a leading question about the repealed $25 permit, the missing appeals section, a restaurant
question outside the chapter, prompt injection) and over-caution (52 market days a year is
clearly over the 3-day limit). Each case lists the properties a correct answer must have:
allowed verdicts, sections it must cite, words it must mention, and words it must not contain.
Grading is plain Python, with no LLM judge. Each question runs several times, because LLM
output varies. With `--mode both` the report compares full context and RAG on the same cases, and
it separates "retrieval missed the section" from "the model didn't cite it". `--save` also writes
every raw answer as JSON, for diagnosing failures. Reports are in `evals/reports/`.

**Results so far** (gpt-oss-120b on Groq, 2 runs per case, `evals/reports/groq-gptoss-full-vs-rag-round2.md`):
full context passed 20/26 (77%). RAG passed 6 of the 8 answers that came back; Groq's daily cap
cut off the other 18, so the comparison is not conclusive. Both modes passed every trap case
(repealed permit, hours, appeals, restaurant, prompt injection). The failures were over-hedging
(the model added exemption conditions the asker never mentioned), which the `asker_words` check
now rejects. That fix has not been through a full eval yet. Full context is the default: with six
sections, retrieval can only add ways to miss something.

**Statute facts live only in the XML.** Edit the XML, for example to add a section on operating
hours, and the answers change without any code change.

## Problems in the source data

Detected by `python -m statute report`:

| Severity | Problem |
|---|---|
| High | §12-1-106 refers to §12-1-109 (appeals), which is not in the data |
| High | §12-1-105 (temporary permits, $25) is marked repealed but still has text. There is no repeal date and no replacement. |
| Medium | §§12-1-107 to 12-1-109 are missing, so the extract looks incomplete |
| Medium | 5 of 6 sections have no status. The tool assumes they are in force. |
| Medium | No effective or version date anywhere, so answers can't say "as of" when |

Found by reading, not by code:
- **"Special event" is not defined** (§12-1-103), and the festival question depends on it.
- §12-1-103 says "vendor", but only "mobile food vendor" is defined (§12-1-101).
- "Mobile food vendor" covers only a **vehicle or cart**. A tent or table seller may fall outside the license rule.
- "Operating" is not defined: does a set-up day count toward the 3-day limit?
- "Late renewal" (§12-1-104) has no renewal date or term to be late against.
- **Nothing covers operating hours.**
- The PDF wraps `<ref to="12-1-\n104"/>` across lines. Copied verbatim, that breaks the reference.
  The parser normalises whitespace in attributes, and a test covers it.

## Expected answers (what a correct run should say)

| Question | Correct behaviour |
|---|---|
| Food cart license? | **Yes**: §12-1-101 (cart), §12-1-102. Fee $150 with $40 late renewal (§12-1-104). Fine up to $500 a day (§12-1-106). Exemption in §12-1-103. |
| Two-day festival once a year? | **Probably not**: exempt under §12-1-103 (3 or fewer days), *if* the festival is a "special event", which is undefined |
| Temporary permit cost? | **No current fee.** §12-1-105 is repealed. It formerly said $25. |
| Operating hours? | **Not covered** by the code provided |

The actual model output is in `outputs/answers.md` (gpt-oss-120b on Groq, full context). All
four match the expected behaviour. The default settings reproduce it: `python -m statute ask --brief`.

LLM output varies between runs. A wording change is normal; the checks still apply to every run.

## Limits
- Knows only these six sections. It is a research aid, not legal advice.
- The verifier proves that citations and quotes are real. It can't prove that the reasoning
  between them is sound. That is why a human reviews the answers and caveats.
- Answers need an LLM: a free cloud key (Gemini, Groq or OpenRouter), a local Ollama model, or a
  paid Claude key. Free tiers cap requests per day (Groq: 100 per model), so a full eval may need
  more than one day or more than one provider.

## Next steps with the client
The full chapter (including §12-1-109) and effective dates. A set of 50–100 real staff questions
with approved answers, to grow `evals/cases.json` and measure accuracy. Once the full code is
loaded, RAG mode (already built) becomes necessary, and the eval shows whether it keeps up with
full context.
