import json
import re
from urllib.parse import urlparse

from state import State
from llm import ask

# ---------- How much we trust each site ----------
# Every source gets one of four levels:
#   trusted   known reliable sites, and government / university / international bodies
#   normal    anything we don't know either way (most of the web)
#   doubtful  red flags: blogs, forums, odd web addresses, no https
#   blocked   misinformation sites, social media, AI answer sites, search engine pages
# Blocked sources are removed. Doubtful ones are kept, but they can't be the ONLY proof of an answer
# and they're left out of the contradiction check.

# Sites that are always removed. A site also matches its subdomains (old.reddit.com, m.facebook.com).
BLOCKED_SITES = {
    # forums, Q&A and social media: anyone can post anything
    "reddit.com", "quora.com", "answers.com", "ask.com", "brainly.com", "facebook.com", "instagram.com",
    "tiktok.com", "x.com", "twitter.com", "pinterest.com", "threads.net", "4chan.org",
    # search engines and AI answer sites: they repeat other pages or write their own answers
    "bing.com", "yahoo.com", "duckduckgo.com", "glarity.app", "perplexity.ai", "chatgpt.com",
    "you.com", "phind.com", "character.ai",
    # sites with a record of publishing false or made-up stories
    # (marked deprecated or blacklisted on Wikipedia's list of reliable sources, WP:RSP; check it when updating)
    "naturalnews.com", "infowars.com", "breitbart.com", "dailymail.co.uk", "thesun.co.uk",
    "thegatewaypundit.com", "theepochtimes.com", "zerohedge.com", "occupydemocrats.com",
    "rt.com", "sputniknews.com", "globalresearch.ca", "beforeitsnews.com", "mercola.com",
}

# Sites known for careful, checked information.
TRUSTED_SITES = {
    # science and medicine
    "nature.com", "science.org", "sciencedirect.com", "springer.com", "wiley.com", "nejm.org",
    "thelancet.com", "bmj.com", "jamanetwork.com", "cochranelibrary.com", "plos.org", "cell.com",
    "mayoclinic.org", "clevelandclinic.org", "hopkinsmedicine.org", "britannica.com",
    # computing research and documentation
    "acm.org", "ieee.org", "arxiv.org", "python.org", "w3.org", "mozilla.org",
    "ibm.com", "microsoft.com", "langchain.com",
    # news agencies and public broadcasters
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "abc.net.au",
}

# Web address endings that only official bodies can get, e.g. nih.gov, unimelb.edu.au, who.int
TRUSTED_ENDINGS = (".gov", ".edu", ".mil", ".int", ".gov.au", ".edu.au", ".ac.uk", ".gov.uk",
                   ".nhs.uk", ".ac.nz", ".govt.nz", ".gc.ca", ".europa.eu")

# Red flags that make an unknown site doubtful
BLOG_SITES = {"blogspot.com", "wordpress.com", "medium.com", "substack.com", "tumblr.com",
              "weebly.com", "wixsite.com", "hubpages.com", "livejournal.com"}
CHEAP_ENDINGS = (".xyz", ".top", ".click", ".buzz", ".icu", ".loan", ".win", ".cfd", ".rest")
FORUM_PATH = re.compile(r"/(forums?|community|answers|discussions?|threads?|comments)(/|$)")

LEVEL_ORDER = {"trusted": 0, "normal": 1, "doubtful": 2}

# Quote check: a quote of 3+ words needs 80% of its words in the source.
# A shorter one (e.g. "LangChain") must appear exactly and not just repeat the question.
MIN_QUOTE_WORDS = 3
MIN_QUOTE_MATCH = 0.8

SYSTEM = "You check research sources for a research assistant. Reply only with JSON."


# Verifier (Anudi): check the sources answer each sub-question and don't contradict each other.
# Llama must quote its evidence, and the code checks that quote is really in the source.
# Returns {"verdict": "ok" or "retry", "feedback": what search should look for next}.
def verifier(state: State, ask_fn=ask) -> dict:
    plan = state["plan"] or [state["question"]]

    # Step 1: give each source a trust level, drop the blocked ones (no model needed)
    usable = sort_by_trust(state["sources"])
    report_trust(state["sources"])

    if not usable:
        print("[verifier] retry: no usable sources")
        return {"verdict": "retry", "feedback": "No usable sources found. Search for sources from reliable sites."}

    problems = []

    # Step 2: one sub-question at a time, is it answered? (checked quote from a source that isn't doubtful)
    for sub_question in plan:
        if not is_answered(sub_question, usable, ask_fn):
            problems.append(f"No source answers: '{sub_question}'")

    # Step 3: do any two sources contradict each other? Doubtful sources are left out of this,
    # so a dodgy site can't make a good one look wrong.
    solid = [s for s in usable if trust_level(s.get("url", "")) != "doubtful"]
    if len(solid) >= 2:
        for (a, b), about in find_contradictions(solid, ask_fn):
            label = f" about {about}" if about else ""
            problems.append(f"Sources disagree{label}: '{solid[a - 1].get('title', '?')}' "
                            f"vs '{solid[b - 1].get('title', '?')}'")

    # Step 4: the verdict
    if problems:
        print(f"[verifier] retry: {len(problems)} problem(s)")
        return {"verdict": "retry", "feedback": "; ".join(problems)}
    print("[verifier] ok")
    return {"verdict": "ok", "feedback": ""}


# Ask Llama about ONE sub-question. It only counts as answered if Llama's quote is really in a source,
# and that source isn't doubtful.
def is_answered(sub_question: str, sources: list[dict], ask_fn) -> bool:
    prompt = f"""Question: {sub_question}

Sources (most reliable first):
{numbered(sources)}

Does any source give real information that answers the question?
A title on its own, or an empty or cut-off snippet, does not count.
If more than one source answers it, pick the most reliable one.
If yes, copy the full sentence from that source's text that contains the answer.

Reply with JSON in exactly this shape:
{{"answered": true or false, "source": the source number or null, "quote": "the sentence copied from the source, or empty"}}"""

    reply = read_json(ask_fn(prompt, system=SYSTEM, json_mode=True, temperature=0))
    if reply is None:
        print(f"[verifier] could not read Llama's answer for '{sub_question}', not counting it as a problem")
        return True
    if not is_yes(reply.get("answered")):
        print(f"[verifier] not answered: '{sub_question}'")
        return False

    quote = str(reply.get("quote") or "")
    # Which sources really contain the quote? Llama's own number goes first, as it may be wrong.
    n = to_number(reply.get("source"))
    order = list(range(1, len(sources) + 1))
    if n is not None and 1 <= n <= len(sources):
        order.remove(n)
        order.insert(0, n)
    matches = [i for i in order if quote_found(quote, sources[i - 1], sub_question)]

    if not matches:
        print(f"[verifier] Llama's quote is not in any source, not counted: '{sub_question}' (quote: \"{quote}\")")
        return False
    for i in matches:
        level = trust_level(sources[i - 1].get("url", ""))
        if level != "doubtful":
            print(f"[verifier] answered by source {i} ({level}): '{sub_question}' (quote: \"{quote}\")")
            return True
    print(f"[verifier] not answered: only a doubtful source answers '{sub_question}', not counted")
    return False


# Ask Llama once whether any two sources contradict each other.
# A pair only counts if both quotes are really in the sources AND a second, simpler question agrees.
def find_contradictions(sources: list[dict], ask_fn) -> list:
    prompt = f"""Sources:
{numbered(sources)}

Do any two of these sources state facts that directly contradict each other,
for example different dates, numbers or names for the same thing?
Extra detail, or sources about different topics, are NOT contradictions.

Reply with JSON in exactly this shape:
{{"contradictions": [{{"sources": [first source number, second source number], "about": "a few words",
   "quote_first": "exact words from the first source", "quote_second": "exact words from the second source"}}]}}
Use an empty list if there are none."""

    reply = read_json(ask_fn(prompt, system=SYSTEM, json_mode=True, temperature=0))
    if reply is None:
        print("[verifier] could not read Llama's answer about contradictions, skipping that check")
        return []

    found = []
    for item in as_list(reply.get("contradictions")):
        if not isinstance(item, dict):
            continue
        numbers = [to_number(x) for x in as_list(item.get("sources"))]
        if len(numbers) != 2 or None in numbers or numbers[0] == numbers[1]:
            continue
        a, b = numbers
        if not (1 <= a <= len(sources) and 1 <= b <= len(sources)):
            continue
        quote_a, quote_b = str(item.get("quote_first") or ""), str(item.get("quote_second") or "")
        if not (quote_found(quote_a, sources[a - 1]) and quote_found(quote_b, sources[b - 1])):
            print(f"[verifier] Llama said sources {a} and {b} disagree, but its quotes don't check out, ignoring")
        elif both_can_be_true(quote_a, quote_b, ask_fn):
            print(f"[verifier] Llama said sources {a} and {b} disagree, but on a second check they agree, ignoring")
        else:
            print(f"[verifier] sources {a} and {b} disagree (\"{quote_a}\" vs \"{quote_b}\")")
            found.append(((a, b), str(item.get("about", "")).strip()))
    return found


# The double-check: a single yes/no question about just the two quotes.
def both_can_be_true(statement_a: str, statement_b: str, ask_fn) -> bool:
    prompt = f"""Statement A: "{statement_a}"
Statement B: "{statement_b}"

Can both statements be true at the same time?
Statements that give different details about the same thing can both be true.
Only answer false if they cannot both be true.

Reply with JSON in exactly this shape:
{{"both_true": true or false}}"""
    reply = read_json(ask_fn(prompt, system=SYSTEM, json_mode=True, temperature=0))
    if reply is None:
        return True   # unreadable: don't report a contradiction we can't confirm
    return is_yes(reply.get("both_true"))


# ---------- Trust levels ----------

# "trusted", "normal", "doubtful" or "blocked" for a url
def trust_level(url: str) -> str:
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").removeprefix("www.")
    if not host:
        return "blocked"                       # no real web address, nothing to check it against
    if on_list(host, BLOCKED_SITES):
        return "blocked"
    if on_list(host, TRUSTED_SITES) or host.endswith(TRUSTED_ENDINGS):
        return "trusted"
    if (on_list(host, BLOG_SITES) or host.endswith(CHEAP_ENDINGS) or parsed.scheme != "https"
            or re.fullmatch(r"[\d.]+", host) or FORUM_PATH.search(parsed.path.lower())):
        return "doubtful"
    return "normal"


# True if host is one of the sites, or a subdomain of one ("old.reddit.com" is on reddit.com)
def on_list(host: str, sites: set) -> bool:
    return any(host == site or host.endswith("." + site) for site in sites)


# True if the url is on a blocked site, e.g. "https://www.quora.com/abc" or "https://old.reddit.com/x"
def is_untrusted(url: str) -> bool:
    return trust_level(url) == "blocked"


# Blocked sources removed, the rest sorted: trusted first, then normal, then doubtful.
def sort_by_trust(sources: list[dict]) -> list[dict]:
    kept = [s for s in sources if trust_level(s.get("url", "")) != "blocked"]
    return sorted(kept, key=lambda s: LEVEL_ORDER[trust_level(s.get("url", ""))])


# One line for the log, e.g. "[verifier] sources: 2 trusted, 3 normal, 1 doubtful"
def report_trust(sources: list[dict]) -> None:
    counts = {"trusted": 0, "normal": 0, "doubtful": 0, "blocked": 0}
    blocked_sites = []
    for s in sources:
        level = trust_level(s.get("url", ""))
        counts[level] += 1
        if level == "blocked":
            blocked_sites.append(urlparse(s.get("url", "")).hostname or "no web address")
    print(f"[verifier] sources: {counts['trusted']} trusted, {counts['normal']} normal, "
          f"{counts['doubtful']} doubtful")
    if blocked_sites:
        print(f"[verifier] skipped {len(blocked_sites)} source(s) from blocked sites: "
              f"{', '.join(sorted(set(blocked_sites)))}")


# ---------- Small helpers ----------

# True if Llama's quote really comes from this source's text. Ignores capitals and punctuation.
def quote_found(quote: str, source: dict, question: str = "") -> bool:
    quote_words = words(quote)
    text_words = words(source.get("snippet", ""))
    if not quote_words:
        return False
    if len(quote_words) >= MIN_QUOTE_WORDS:
        # longer quote: most words must match, allowing small copying slips
        matched = sum(1 for w in quote_words if w in set(text_words))
        return matched / len(quote_words) >= MIN_QUOTE_MATCH
    # short answer: exact match, and not just words from the question
    in_text = f" {' '.join(quote_words)} " in f" {' '.join(text_words)} "
    adds_something = any(w not in set(words(question)) for w in quote_words)
    return in_text and adds_something


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


# The sources as a numbered list for the prompt, each with its trust level
def numbered(sources: list[dict]) -> str:
    return "\n\n".join(
        f"[{i}] {s.get('title', '')} ({s.get('url', '')}) [{trust_level(s.get('url', ''))} site]\n{s.get('snippet', '')}"
        for i, s in enumerate(sources, 1)
    )


# Llama's reply as a dictionary, or None if it isn't readable JSON
def read_json(text: str):
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    return data if isinstance(data, dict) else None


# true, "true" and "yes" all count as yes
def is_yes(value) -> bool:
    return value is True or str(value).strip().lower() in ("true", "yes")


def as_list(value) -> list:
    return value if isinstance(value, list) else []


# 3, "3" and "[3]" all become 3; anything else becomes None
def to_number(value):
    try:
        return int(str(value).strip(" []"))
    except ValueError:
        return None


# Standalone check with the real model. Run from se-3: python -m agents.verifier
if __name__ == "__main__":
    example = {
        "question": "What is LangGraph used for?",
        "plan": ["Who created LangGraph?", "What is LangGraph used for?", "When was LangGraph first released?"],
        "sources": [
            {"title": "What is LangGraph? - IBM", "url": "https://www.ibm.com/think/topics/langgraph",
             "snippet": "LangGraph, created by LangChain, is an open source AI agent framework designed to "
                        "build, deploy and manage complex generative AI agent workflows."},
            {"title": "What is LangGraph - GeeksforGeeks",
             "url": "https://www.geeksforgeeks.org/machine-learning/what-is-langgraph/",
             "snippet": "LangGraph is an open-source framework from LangChain designed to build and manage "
                        "AI agent workflows using graph-based structures."},
            {"title": "What is LangGraph? (made-up forum answer)", "url": "https://www.quora.com/What-is-LangGraph",
             "snippet": "LangGraph is a framework for AI agents that was made by Google."},
        ],
        "verdict": "", "feedback": "", "retry_count": 0, "final_report": "",
    }
    print(verifier(example))