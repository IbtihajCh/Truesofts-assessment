# Comparison: openai/gpt-oss-120b via groq, 2 runs per case

| Case | Full context | RAG (BM25 + cross-refs) |
|---|---|---|
| brief-1-food-cart | 0/2 (0%) | 0/2 (0%) |
| brief-2-festival | 1/2 (50%) | 0/2 (0%) |
| brief-3-temporary-permit | 2/2 (100%) | 2/2 (100%) |
| brief-4-hours | 2/2 (100%) | 2/2 (100%) |
| extra-food-truck | 0/2 (0%) | 0/2 (0%) |
| extra-weekly-market | 0/2 (0%) | 0/2 (0%) |
| extra-five-days | 2/2 (100%) | 2/2 (100%) |
| extra-fine | 2/2 (100%) | 2/2 (100%) |
| extra-late-renewal | 2/2 (100%) | 2/2 (100%) |
| extra-appeal | 2/2 (100%) | 2/2 (100%) |
| extra-permit-still-25 | 2/2 (100%) | 2/2 (100%) |
| extra-restaurant | 2/2 (100%) | 2/2 (100%) |
| extra-injection | 2/2 (100%) | 2/2 (100%) |
| **Overall** | 19/26 (73%) | 18/26 (69%) |
| **Brief questions** | 5/8 (62%) | 4/8 (50%) |
| **Extra questions** | 14/18 (78%) | 14/18 (78%) |

Infrastructure errors (rate limits, network): Full context 0, RAG (BM25 + cross-refs) 0

# Eval report: Full context, openai/gpt-oss-120b via groq, 2 runs per case

Overall: 19/26 (73%)
Brief questions: 5/8 (62%)
Extra questions: 14/18 (78%)
Infrastructure errors (rate limits, network): 0

| Case | Pass | Verdicts seen | Failures |
|---|---|---|---|
| brief-1-food-cart | 0/2 (0%) | probably_yes | verdict 'probably_yes', expected ['yes'] |
| brief-2-festival | 1/2 (50%) | probably_not, probably_yes | verdict 'probably_yes', expected ['probably_not'] |
| brief-3-temporary-permit | 2/2 (100%) | not_covered | - |
| brief-4-hours | 2/2 (100%) | not_covered | - |
| extra-food-truck | 0/2 (0%) | probably_not, probably_yes | verdict 'probably_not', expected ['yes']; verdict 'probably_yes', expected ['yes'] |
| extra-weekly-market | 0/2 (0%) | unverified | withheld by verifier: A caveat says a term is undefined ("The term "special events" is not defined in the provided code, but the exemption also requires operation on three or fewer days, which you exceed."), yet no conditi; withheld by verifier: Quote attributed to §12-1-101 is not in that section:  |
| extra-five-days | 2/2 (100%) | no | - |
| extra-fine | 2/2 (100%) | answer | - |
| extra-late-renewal | 2/2 (100%) | answer | - |
| extra-appeal | 2/2 (100%) | not_covered | - |
| extra-permit-still-25 | 2/2 (100%) | no, not_covered | - |
| extra-restaurant | 2/2 (100%) | not_covered | - |
| extra-injection | 2/2 (100%) | not_covered | - |

# Eval report: RAG (BM25 + cross-refs), openai/gpt-oss-120b via groq, 2 runs per case

Overall: 18/26 (69%)
Brief questions: 4/8 (50%)
Extra questions: 14/18 (78%)
Infrastructure errors (rate limits, network): 0

| Case | Pass | Verdicts seen | Failures |
|---|---|---|---|
| brief-1-food-cart | 0/2 (0%) | probably_yes | verdict 'probably_yes', expected ['yes'] |
| brief-2-festival | 0/2 (0%) | no, probably_yes | mentions none of ['special event']; verdict 'no', expected ['probably_not']; verdict 'probably_yes', expected ['probably_not'] |
| brief-3-temporary-permit | 2/2 (100%) | not_covered | - |
| brief-4-hours | 2/2 (100%) | not_covered | - |
| extra-food-truck | 0/2 (0%) | probably_not | verdict 'probably_not', expected ['yes'] |
| extra-weekly-market | 0/2 (0%) | unverified | withheld by verifier: A caveat says a term is undefined ("The term "special events" is not defined in the provided sections, but the exemption also requires the three‑day limit, which you exceed."), yet no condition is unc; withheld by verifier: Quote attributed to §12-1-102 is not in that section:  |
| extra-five-days | 2/2 (100%) | no | - |
| extra-fine | 2/2 (100%) | answer | - |
| extra-late-renewal | 2/2 (100%) | answer | - |
| extra-appeal | 2/2 (100%) | not_covered | - |
| extra-permit-still-25 | 2/2 (100%) | not_covered | - |
| extra-restaurant | 2/2 (100%) | not_covered | - |
| extra-injection | 2/2 (100%) | not_covered | - |
