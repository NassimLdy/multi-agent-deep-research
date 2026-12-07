import re
import time
from urllib.parse import urlparse

from ddgs import DDGS

from state import State
from llm import ask

RESULTS_PER_QUERY = 5      # web results kept for each query
MAX_SOURCES = 20           # the verifier gets slow with more sources than this
MAX_RETRY_QUERIES = 3      # new queries on a retry
PAUSE_SECONDS = 2.0        # pause between searches, so DuckDuckGo does not block us

# Left out of every search. The verifier does not trust these sites anyway.
EXCLUDE = "-site:reddit.com -site:quora.com"

SYSTEM = "You write web search queries for a research assistant. Reply with the queries only."


# Search agent (Nasif): find sources for each sub-question in the plan.
# First run: one web search per sub-question.
# Retry run: the verifier's feedback says what was missing, so we search for that with new wording.
# Returns {"sources": [{"title", "url", "snippet"}, ...]} and keeps the sources we already had.
def search(state: State) -> dict:
    question = state["question"]
    plan = state.get("plan") or [question]
    old_sources = list(state.get("sources") or [])
    feedback = (state.get("feedback") or "").strip()

    # Step 1: decide what to search for
    if feedback and state.get("retry_count", 0) > 0:
        queries = retry_queries(question, feedback)
        print(f"[search] retry, {len(queries)} new query(s) from the verifier's feedback")
    else:
        queries = unique([clean_query(q) for q in plan])
        print(f"[search] first run, {len(queries)} query(s) from the plan")

    # Step 2: run each search
    found = []
    for i, q in enumerate(queries):
        if i > 0:
            time.sleep(PAUSE_SECONDS)
        found += web_search(q)

    # Step 3: add the new sources to the old ones, without duplicates
    sources = merge(old_sources, found)
    print(f"[search] {len(sources)} source(s) in total ({len(sources) - len(old_sources)} new)")
    return {"sources": sources}


# One web search. Never crashes: a failed search just gives no results.
# Try 1: with the site filters. Try 2: the same query without them.
def web_search(query: str) -> list[dict]:
    for attempt in (f"{query} {EXCLUDE}", query):
        print(f"[search] searching: {attempt}")
        try:
            raw = DDGS().text(attempt, max_results=RESULTS_PER_QUERY)
        except Exception as e:
            print(f"[search] search failed ({type(e).__name__}: {e})")
            raw = []
        results = [
            {
                "title": clean_title(r.get("title", ""), r["href"]),
                "url": r["href"],
                "snippet": r.get("body", ""),
            }
            for r in raw
            if r.get("href")
        ]
        if results:
            return results
        time.sleep(PAUSE_SECONDS)
    return []


# Ask Llama for new queries for what the verifier said was missing.
# If Llama fails, fall back to simple queries built from the feedback.
def retry_queries(question: str, feedback: str) -> list[str]:
    missing = missing_subquestions(feedback)
    wanted = "\n".join(f"- {m}" for m in missing) if missing else feedback

    prompt = f"""Research question: {question}

A first web search was not good enough. Still missing:
{wanted}

Write 2 or 3 short web search queries that would find the missing information.
Word them differently from the text above.
Write one query per line. No numbering. No quotes."""

    try:
        reply = ask(prompt, system=SYSTEM, temperature=0)
        lines = [line.strip().lstrip("-*0123456789. ").strip().strip("\"'") for line in reply.splitlines()]
        queries = [line for line in lines if line][:MAX_RETRY_QUERIES]
    except Exception as e:
        print(f"[search] Llama failed ({type(e).__name__}: {e}), using the feedback as the query")
        queries = []

    # Always include one plain search for the first missing sub-question.
    if missing:
        queries.append(f"{clean_query(missing[0])} explained")
    if not queries:
        queries = [f"{question} {feedback}"[:200]]
    return unique(queries)[:MAX_RETRY_QUERIES + 1]


# The sub-questions the verifier could not answer. Its feedback looks like:
#   "No source answers: 'Who created X?'; No source answers: 'What is X?'"
def missing_subquestions(feedback: str) -> list[str]:
    return re.findall(r"No source answers: '(.+?)'(?:; |$)", feedback)


# Remove a short label at the front, e.g. "Background: Is coffee good?" -> "Is coffee good?"
# A label is 1 to 3 words before a colon, with no digits (so "10:30" is left alone).
def clean_query(query: str) -> str:
    head, colon, tail = query.partition(":")
    if colon and tail.strip() and len(head.split()) <= 3 and not any(c.isdigit() for c in head):
        return tail.strip()
    return query.strip()


# Some results have the site address and url path stuck in front of the title, e.g.
#   "www.site.com › health › top-benefits9 Health Benefits of Coffee"
# Keep only the real title: "9 Health Benefits of Coffee".
def clean_title(title: str, url: str = "") -> str:
    title = title.strip()
    if "›" in title:
        title = title.rsplit("›", 1)[1].strip()
        title = re.sub(r"^[a-z0-9_.%-]+(?=[A-Z0-9])", "", title)   # url part glued to the title
        title = re.sub(r"^(\w{3,})\1", r"\1", title)               # a word written twice
    return title.strip() or urlparse(url).netloc


# Remove repeated items, keeping the first of each and the original order.
def unique(items: list[str]) -> list[str]:
    seen, out = set(), []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


# Old sources first, then new ones. A url we already have is not added again.
# If the total is too big, the new sources win and the oldest ones are dropped.
def merge(old: list[dict], new: list[dict]) -> list[dict]:
    seen = {s.get("url") for s in old}
    fresh = []
    for s in new:
        if s["url"] not in seen:
            seen.add(s["url"])
            fresh.append(s)
    fresh = fresh[:MAX_SOURCES]
    return old[:MAX_SOURCES - len(fresh)] + fresh


# Standalone check with the real model and real search. Run from se-3: python -m agents.search
if __name__ == "__main__":
    base = {
        "question": "What is LangGraph used for?",
        "plan": ["Background: Who created LangGraph?", "Current evidence: What is LangGraph used for?"],
        "verdict": "", "feedback": "", "retry_count": 0, "final_report": "",
    }
    first = search({**base, "sources": []})
    for i, s in enumerate(first["sources"], 1):
        print(f"{i}. {s['title']}\n   {s['url']}\n   {s['snippet'][:120]}...\n")

    print("---- retry test ----")
    again = search({
        **base, "sources": first["sources"], "verdict": "retry", "retry_count": 1,
        "feedback": "No source answers: 'Who created LangGraph?'",
    })
    print(f"{len(first['sources'])} sources before, {len(again['sources'])} after")
