# Evaluation metrics, run 2

## multi-agent

| Q | time_s | retries | facts | sources | cite_exact | cite_any | judge_acc | judge_n | coverage | retry_new_sources | retry_new_avg | uncited_sentences | planner_calls | planner_invalid | planner_fallback | unreadable_replies | call_errors | total_calls |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Q1 | 73.7 | 0 | 6 | 4 | 1.00 | 1.00 | 0.67 | 6 | 1.00 | no retry | - | - | 1 | 0 | 0 | 0 | 0 | 15 |
| Q2 | 40.9 | 0 | 4 | 2 | 1.00 | 1.00 | 0.75 | 4 | 1.00 | no retry | - | - | 1 | 0 | 0 | 0 | 0 | 16 |
| Q3 | 50.8 | 0 | 4 | 3 | 1.00 | 1.00 | 0.75 | 4 | 1.00 | no retry | - | - | 1 | 0 | 0 | 0 | 0 | 19 |
| Q4 | 56.6 | 0 | 9 | 6 | 1.00 | 1.00 | 0.89 | 9 | 1.00 | no retry | - | - | 1 | 0 | 0 | 0 | 0 | 19 |
| Q5 | 41.5 | 0 | 8 | 4 | 0.88 | 1.00 | 0.50 | 8 | 1.00 | no retry | - | - | 1 | 0 | 0 | 0 | 0 | 18 |
| **avg** | 52.70 | 0.00 | 6.20 | 3.80 | 0.97 | 1.00 | 0.71 | 6.20 | 1.00 | - | - | - | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | 17.40 |

## baseline

| Q | time_s | retries | facts | sources | cite_exact | cite_any | judge_acc | judge_n | coverage | retry_new_sources | retry_new_avg | uncited_sentences | planner_calls | planner_invalid | planner_fallback | unreadable_replies | call_errors | total_calls |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Q1 | 11.1 | - | - | 3 | - | - | 0.50 | 6 | - | - | - | 10 | - | - | - | 0 | 0 | 1 |
| Q2 | 15.9 | - | - | 5 | - | - | 0.44 | 9 | - | - | - | 12 | - | - | - | 0 | 0 | 1 |
| Q3 | 15.4 | - | - | 5 | - | - | 0.20 | 10 | - | - | - | 10 | - | - | - | 0 | 0 | 1 |
| Q4 | 9.8 | - | - | 3 | - | - | 0.20 | 5 | - | - | - | 9 | - | - | - | 0 | 0 | 1 |
| Q5 | 9.7 | - | - | 5 | - | - | 0.36 | 11 | - | - | - | 6 | - | - | - | 0 | 0 | 1 |
| **avg** | 12.38 | - | - | 4.20 | - | - | 0.34 | 8.20 | - | - | - | 9.40 | - | - | - | 0.00 | 0.00 | 1.00 |

## Run 1 vs run 2

| Q | system | time run1 | time run2 | facts run1 | facts run2 | sources run1 | sources run2 |
|---|---|---|---|---|---|---|---|
| Q1 | multi-agent | 52.7 | 73.7 | 7 | 6 | 5 | 4 |
| Q1 | baseline | 10.8 | 11.1 | - | - | 5 | 3 |
| Q2 | multi-agent | 60.6 | 40.9 | 4 | 4 | 3 | 2 |
| Q2 | baseline | 24.9 | 15.9 | - | - | 0 | 5 |
| Q3 | multi-agent | 61.5 | 50.8 | 3 | 4 | 3 | 3 |
| Q3 | baseline | 17.0 | 15.4 | - | - | 5 | 5 |
| Q4 | multi-agent | 157.4 | 56.6 | 6 | 9 | 5 | 6 |
| Q4 | baseline | 19.7 | 9.8 | - | - | 4 | 3 |
| Q5 | multi-agent | 61.9 | 41.5 | 4 | 8 | 3 | 4 |
| Q5 | baseline | 12.6 | 9.7 | - | - | 5 | 5 |

## Warnings (metrics skipped or incomplete)

- none
