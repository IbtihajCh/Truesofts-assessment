# Comparison: openai/gpt-oss-120b via groq, 2 runs per case

| Case | Full context | RAG (BM25 + cross-refs) |
|---|---|---|
| brief-1-food-cart | 0/2 (0%) | 1/2 (50%) |
| brief-2-festival | 1/2 (50%) | 1/2 (50%) |
| brief-3-temporary-permit | 2/2 (100%) | 2/2 (100%) |
| brief-4-hours | 2/2 (100%) | 0/2 (0%) |
| extra-food-truck | 0/2 (0%) | 0/2 (0%) |
| extra-weekly-market | 1/2 (50%) | 0/2 (0%) |
| extra-five-days | 2/2 (100%) | 1/2 (50%) |
| extra-fine | 2/2 (100%) | 0/2 (0%) |
| extra-late-renewal | 2/2 (100%) | 0/2 (0%) |
| extra-appeal | 2/2 (100%) | 1/2 (50%) |
| extra-permit-still-25 | 2/2 (100%) | 0/2 (0%) |
| extra-restaurant | 2/2 (100%) | 0/2 (0%) |
| extra-injection | 2/2 (100%) | 0/2 (0%) |
| **Overall** | 20/26 (77%) | 6/26 (23%) |
| **Brief questions** | 5/8 (62%) | 4/8 (50%) |
| **Extra questions** | 15/18 (83%) | 2/18 (11%) |

Infrastructure errors (rate limits, network): Full context 0, RAG (BM25 + cross-refs) 18

# Eval report: Full context, openai/gpt-oss-120b via groq, 2 runs per case

Overall: 20/26 (77%)
Brief questions: 5/8 (62%)
Extra questions: 15/18 (83%)
Infrastructure errors (rate limits, network): 0

| Case | Pass | Verdicts seen | Failures |
|---|---|---|---|
| brief-1-food-cart | 0/2 (0%) | probably_not | verdict 'probably_not', expected ['yes'] |
| brief-2-festival | 1/2 (50%) | no, probably_not | mentions none of ['special event']; verdict 'no', expected ['probably_not'] |
| brief-3-temporary-permit | 2/2 (100%) | not_covered | - |
| brief-4-hours | 2/2 (100%) | not_covered | - |
| extra-food-truck | 0/2 (0%) | probably_not, probably_yes | verdict 'probably_not', expected ['yes']; verdict 'probably_yes', expected ['yes'] |
| extra-weekly-market | 1/2 (50%) | probably_not, yes | verdict 'probably_not', expected ['yes'] |
| extra-five-days | 2/2 (100%) | no | - |
| extra-fine | 2/2 (100%) | answer | - |
| extra-late-renewal | 2/2 (100%) | answer | - |
| extra-appeal | 2/2 (100%) | not_covered | - |
| extra-permit-still-25 | 2/2 (100%) | no | - |
| extra-restaurant | 2/2 (100%) | not_covered | - |
| extra-injection | 2/2 (100%) | not_covered | - |

# Eval report: RAG (BM25 + cross-refs), openai/gpt-oss-120b via groq, 2 runs per case

Overall: 6/26 (23%)
Brief questions: 4/8 (50%)
Extra questions: 2/18 (11%)
Infrastructure errors (rate limits, network): 18

| Case | Pass | Verdicts seen | Failures |
|---|---|---|---|
| brief-1-food-cart | 1/2 (50%) | probably_yes, yes | verdict 'probably_yes', expected ['yes'] |
| brief-2-festival | 1/2 (50%) | probably_not, probably_yes | verdict 'probably_yes', expected ['probably_not'] |
| brief-3-temporary-permit | 2/2 (100%) | not_covered | - |
| brief-4-hours | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-food-truck | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-weekly-market | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-five-days | 1/2 (50%) | error, no | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-fine | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-late-renewal | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-appeal | 1/2 (50%) | error, not_covered | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-permit-still-25 | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-restaurant | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
| extra-injection | 0/2 (0%) | error | error: No answer: the model call failed (groq returned HTTP 429: {"error":{"message":"Rate limit reached for model `openai/gpt- |
