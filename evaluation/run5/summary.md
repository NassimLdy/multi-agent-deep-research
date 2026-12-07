# Run 5 summary: 10 new questions, real DuckDuckGo search

Data only: tables and counts computed from the saved files. Same metrics and definitions as run 2.

## Questions

- Q1: What are the main differences between retrieval-augmented generation and fine-tuning for adding domain knowledge to LLMs?
- Q2: What are the main benefits and risks of intermittent fasting for weight loss?
- Q3: How does the Model Context Protocol (MCP) work and what problems does it solve for LLM tool use?
- Q4: What are the main causes of the decline of bee populations and what mitigation strategies exist?
- Q5: How do solid-state batteries differ from lithium-ion batteries, and what challenges delay their commercialisation?
- Q6: What are the main approaches to defending LLM agents against prompt injection?
- Q7: What is the evidence on the effect of remote work on employee productivity?
- Q8: How does CRISPR-Cas9 gene editing work and what are its main ethical concerns?
- Q9: What are the main differences between the Transformer and state-space models such as Mamba for sequence modelling?
- Q10: What are the main strategies used to reduce the energy consumption of training large language models?

## Multi-agent

| Q | time (s) | retries | facts | sources | citation exact | citation exact+fuzzy | judge supported | judge n | coverage |
|---|---|---|---|---|---|---|---|---|---|
| Q1 | 98.30 | 1 | 4 | 3 | 1 | 1 | 1 | 4 | 1 |
| Q2 | 58.40 | 0 | 6 | 4 | 1 | 1 | 1 | 6 | 1 |
| Q3 | 50.90 | 0 | 6 | 3 | 1 | 1 | 1 | 6 | 1 |
| Q4 | 35.60 | 0 | 5 | 4 | 1 | 1 | 0.80 | 5 | 1 |
| Q5 | 51.40 | 0 | 4 | 4 | 1 | 1 | 0.50 | 4 | 1 |
| Q6 | 52.50 | 0 | 8 | 6 | 0.88 | 1 | 0.62 | 8 | 1 |
| Q7 | 54.60 | 0 | 4 | 3 | 1 | 1 | 1 | 4 | 0.67 |
| Q8 | 48.30 | 0 | 8 | 6 | 1 | 1 | 0.88 | 8 | 1 |
| Q9 | 49.20 | 0 | 2 | 2 | 1 | 1 | 1 | 2 | 0.67 |
| Q10 | 35.70 | 0 | 6 | 6 | 0.83 | 0.83 | 0.67 | 6 | 1 |
| **avg** | 53.49 | 0.10 | 5.30 | 4.10 | 0.97 | 0.98 | 0.85 | 5.30 | 0.93 |

Pooled judge rate (all judged facts): 0.83 (44 supported of 53).

## Baseline

| Q | time (s) | sources | judge supported | judge n | uncited sentences |
|---|---|---|---|---|---|
| Q1 | 8 | 5 | 0.50 | 6 | 9 |
| Q2 | 9.30 | 5 | 0 | 6 | 9 |
| Q3 | 17 | 5 | 0.77 | 13 | 4 |
| Q4 | 16.80 | 3 | 0.50 | 6 | 11 |
| Q5 | 9.30 | 5 | 0.30 | 10 | 7 |
| Q6 | 8.30 | 4 | 0.25 | 8 | 6 |
| Q7 | 6.10 | 5 | 0.55 | 11 | 7 |
| Q8 | 11 | 5 | 0.30 | 10 | 14 |
| Q9 | 9.10 | 5 | 0.78 | 9 | 7 |
| Q10 | 8.30 | 4 | 0.50 | 8 | 9 |
| **avg** | 10.32 | 4.60 | 0.44 | 8.70 | 8.30 |

Pooled judge rate (all judged cited sentences): 0.47 (41 supported of 87).

## Retries (multi-agent, real search)

1 of 10 questions started at least one retry, 1 retries in total, 44.9 s added, 12 new sources found.

| Q | Retry | What failed (verifier feedback) | New sources | Time added | Verifier then |
|---|---|---|---|---|---|
| Q1 | 1 | No source answers: 'What are the key advantages and disadvantages of using retrieval-augmented generation compared to fine-tuning for adding domain knowledge to LLMs?' | 12 | 44.9s | ok |

Full per-retry log: `retry_report.md`.

## Llama failures (multi-agent)

| Q | planner calls | planner invalid | planner fallback | unreadable replies | call errors | total calls |
|---|---|---|---|---|---|---|
| Q1 | 1 | 0 | 0 | 0 | 0 | 20 |
| Q2 | 1 | 0 | 0 | 0 | 0 | 17 |
| Q3 | 1 | 0 | 0 | 0 | 0 | 21 |
| Q4 | 1 | 0 | 0 | 0 | 0 | 16 |
| Q5 | 1 | 0 | 0 | 0 | 0 | 18 |
| Q6 | 1 | 0 | 0 | 0 | 0 | 18 |
| Q7 | 1 | 0 | 0 | 0 | 0 | 19 |
| Q8 | 1 | 0 | 0 | 0 | 0 | 17 |
| Q9 | 1 | 0 | 0 | 0 | 0 | 19 |
| Q10 | 1 | 0 | 0 | 0 | 0 | 16 |

Crashed runs: none.

## Definitions and limits

- Source text = the search-engine snippet, not the full page; the quote check and the judge only see the snippet.
- Citation accuracy is high by construction (the synthesizer already checks that the quote is in the source).
- The judge is the same Llama 3.1 8B (strict prompt, temperature 0). Multi-agent units are (fact, source) pairs; baseline units are cited sentences, supported if any cited snippet supports them; uncited baseline sentences are not judged.
- Coverage is structural: a sub-question counts if its heading has a fact or an "already answered" pointer.
- One run per question, live web results, so numbers vary from run to run.
