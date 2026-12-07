# Multi-agent deep research (LangGraph + local Llama)

Team project for COS60011 (Swinburne, Team SE-3). A research question goes through four agents and comes out as a short report where every fact is tied to a quote in a web source.

```
question -> planner -> search (DuckDuckGo) -> verifier --ok--> synthesizer -> cited report
                          ^                      |
                          +------- retry --------+   (max 3 retries)
```

- **Planner**: Llama 3.1 8B splits the question into 3 to 5 sub-questions (JSON output, validated, one retry).
- **Search**: one DuckDuckGo query per sub-question; on a retry it searches again using the verifier's feedback.
- **Verifier**: checks that each sub-question is answered by a quote that really appears in a source, flags contradictions between sources, and ranks sources by trust level.
- **Synthesizer**: keeps only facts whose quote is found in the cited source, then writes the report with numbered references.
- **Orchestrator** (`graph.py`): LangGraph `StateGraph`. Each agent is wrapped so that a crash uses a fallback instead of stopping the run, and the retry cap is enforced here.

The LLM is Llama 3.1 8B served by Ollama on a GPU node of the OzSTAR cluster. There is also a small web app (Starlette backend, plain HTML/JS frontend) that launches runs and exports the report as .docx.

## What the evaluation shows

Five runs are saved in `evaluation/` (each with raw states, step logs and LLM traces). The most complete one is run 5: 10 new questions, multi-agent vs a single-prompt baseline, live DuckDuckGo results.

| | multi-agent | baseline |
|---|---|---|
| average time per question | 53 s | 10 s |
| facts judged "supported" by the judge (pooled) | 44 of 53 (83 %) | 41 of 87 (47 %) |
| quote found in the cited snippet | 97 % (exact) | not applicable |
| retries started | 1 of 10 questions | not applicable |

Run 4 forces failures with a fake search tool: with an empty search the loop runs to the 3-retry cap and returns an explicit empty report instead of inventing content; with real results on the second try, one retry was enough in all 4 runs.

## Limits

- The judge is the same Llama 3.1 8B that writes the report, so the "supported" rate is a rough indicator, not an independent measure.
- Only search-engine snippets are read, not full pages; the quote check and the judge only see the snippet.
- The baseline comparison is not like for like: baseline sentences without a citation are counted separately (8.3 per question on average) and not judged.
- One run per question with live web results, so numbers change from run to run. Run 4 uses 2 questions, once each.
- Retries almost never trigger on real searches (1 of 10 questions in run 5), so the loop is mostly shown by the forced-failure run.
- If the search tool is permanently broken, the three retries are identical and only add a delay.

## Run it

1. Python 3.12 venv, then `pip install -r requirements.txt`.
2. Install Ollama and pull `llama3.1:8b`. On OzSTAR, `sbatch ollama_serve.sbatch` starts a self-renewing GPU job and writes the server URL to `ollama_url.txt`; elsewhere, set `OLLAMA_URL` (default `http://localhost:11434`). The paths and the Slurm account in the sbatch file are specific to the course cluster.
3. `python main.py "your question"`
4. Web app (optional): put `RO_TOKEN=<16+ characters>` in `~/.env`, then `uvicorn backend.app:app --host 127.0.0.1 --port 8000`.
5. Tests: `pytest tests/` (the verifier test needs Ollama).

## Layout

- `graph.py`, `state.py`, `main.py`, `llm.py`: orchestration, shared state, CLI, Ollama client.
- `agents/`: planner, search, verifier, synthesizer.
- `backend/`, `frontend/`, `tests/`: web app and tests.
- `evaluate*.py`, `evaluation_metrics.py`, `retry_report.py`: evaluation scripts. `evaluation/`: results of runs 1 to 5.
