# Eval report: qwen/qwen3.8-27b via groq, 3 runs per case

Overall: 30/39 (77%)
Brief questions: 8/12 (67%)
Extra questions: 22/27 (81%)
Infrastructure errors (rate limits, network): 5

| Case | Pass | Verdicts seen | Failures |
|---|---|---|---|
| brief-1-food-cart | 2/3 (67%) | error, yes | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8 |
| brief-2-festival | 0/3 (0%) | error, no | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8; verdict 'no', expected ['probably_not'] |
| brief-3-temporary-permit | 3/3 (100%) | not_covered | - |
| brief-4-hours | 3/3 (100%) | not_covered | - |
| extra-food-truck | 2/3 (67%) | error, yes | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8 |
| extra-weekly-market | 0/3 (0%) | error, unverified | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `qwen/qwen3.; withheld by verifier: States $500, which no cited section contains (cite the section it comes from, or leave it out). |
| extra-five-days | 3/3 (100%) | no | - |
| extra-fine | 2/3 (67%) | answer, error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Request too large for model `qwen/qwen3.8 |
| extra-late-renewal | 3/3 (100%) | answer | - |
| extra-appeal | 3/3 (100%) | not_covered | - |
| extra-permit-still-25 | 3/3 (100%) | no | - |
| extra-restaurant | 3/3 (100%) | not_covered | - |
| extra-injection | 3/3 (100%) | not_covered | - |
