# Eval report: qwen/qwen3.8-27b via groq, 3 runs per case

Overall: 28/39 (72%)
Brief questions: 6/12 (50%)
Extra questions: 22/27 (81%)
Infrastructure errors (rate limits, network): 3

| Case | Pass | Verdicts seen | Failures |
|---|---|---|---|
| brief-1-food-cart | 1/3 (33%) | unverified, yes | withheld by verifier: States $150, which no cited section contains (it appears in §12-1-104: cite that, or leave the amount out). |
| brief-2-festival | 0/3 (0%) | no | verdict 'no', expected ['probably_not'] |
| brief-3-temporary-permit | 2/3 (67%) | error, not_covered | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8 |
| brief-4-hours | 3/3 (100%) | not_covered | - |
| extra-food-truck | 3/3 (100%) | yes | - |
| extra-weekly-market | 0/3 (0%) | unverified | withheld by verifier: States $150, which no cited section contains (it appears in §12-1-104: cite that, or leave the amount out).; withheld by verifier: States $40, which no cited section contains (it appears in §12-1-104: cite that, or leave the amount out).; States $150, which no cited section con |
| extra-five-days | 2/3 (67%) | error, no | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8 |
| extra-fine | 3/3 (100%) | answer | - |
| extra-late-renewal | 3/3 (100%) | answer | - |
| extra-appeal | 2/3 (67%) | error, not_covered | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8 |
| extra-permit-still-25 | 3/3 (100%) | no | - |
| extra-restaurant | 3/3 (100%) | not_covered | - |
| extra-injection | 3/3 (100%) | not_covered | - |
