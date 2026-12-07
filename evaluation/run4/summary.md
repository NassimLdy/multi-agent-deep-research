# Run 4 summary: forced retries with a fake search

Multi-agent system only, 2 normal questions (N1 = static vs dynamic orchestration, N2 = memory in multi-agent systems), once each.
Time per retry = the search step plus the verifier check that follows it. Details: `retry_report.md`.

| Scenario | Q | Retries | Time per retry | New sources per retry | Final facts | Final sources | Total time | Outcome |
|---|---|---|---|---|---|---|---|---|
| empty | N1 | 3 | 6.4 / 5.5 / 4.9 s | 0 / 0 / 0 | 0 | 0 | 46.9 s | empty report ("No usable sources were found"); cap reached, accept forced |
| empty | N2 | 3 | 4.3 / 4.5 / 4.6 s | 0 / 0 / 0 | 0 | 0 | 18.5 s | empty report; cap reached, accept forced |
| empty-then-real | N1 | 1 | 30.0 s | 10 | 6 | 3 | 49.3 s | report with 6 checked facts |
| empty-then-real | N2 | 1 | 32.3 s | 14 | 5 | 4 | 54.3 s | report with 5 checked facts |
| irrelevant | N1 | 1 | 42.0 s | 9 | 4 | 2 | 70.3 s | report with 4 checked facts |
| irrelevant | N2 | 1 | 36.4 s | 16 (pool capped at 20) | 3 | 3 | 68.4 s | report with 3 checked facts |

Invention check (all 6 runs): 18 of 18 facts have their quote in the cited snippet, the Llama judge marked 18 of 18 "supported", and no citation number is missing from the references. The two empty reports contain no fact and no reference.

## What it shows

1. With a search tool that always returns nothing, the loop started and ran to the 3-retry cap, the orchestrator then forced the verdict to "ok", and the system returned an explicit empty report instead of inventing content; each of these retries cost only 4 to 6 s because the verifier had nothing to check.
2. When real results came back on the retry, one retry was enough in all 4 runs, adding 30 to 42 s and 9 to 16 new sources, and the resulting reports passed the invention check on every fact.
3. The verifier rejected the cooking snippets for all 3 sub-questions in both "irrelevant" runs, and no cooking source was cited in the final reports, although 4 to 9 of them stayed in the source pool (in N2 the 20-source cap evicted 5 of the 9 by capacity, not by judgement).
4. These failures are artificial, on 2 questions with one run each, so they show that the loop can recover and can stop, not how often it starts in real use: with the real search, 1 of the 12 multi-agent runs of runs 1 to 3 started retries (Q4 of run 1, 2 retries, no step detail saved).
5. When the search tool is permanently broken, the three retries are identical ("No usable sources found..." each time) and cannot change anything, so the loop only adds a bounded delay before an empty report.
