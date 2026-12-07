"""
Tests for agents/verifier.py. They don't call Llama: scripted replies stand in for it.

Run from the se-3 folder:   python tests/test_verifier.py
(or with pytest, if it's installed:   python -m pytest tests/test_verifier.py)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "agents" can be found from tests/

from agents.verifier import verifier, is_untrusted, quote_found, trust_level

IBM = {"title": "IBM", "url": "https://www.ibm.com/langgraph",
       "snippet": "LangGraph, created by LangChain, is an open source AI agent framework."}
GFG = {"title": "GfG", "url": "https://www.geeksforgeeks.org/langgraph",
       "snippet": "LangGraph was first released in 2024 and is used to build agent workflows."}
OTHER = {"title": "Other", "url": "https://example.org/langgraph",
         "snippet": "LangGraph was first released in 2019 by a small team."}
FORUM = {"title": "Forum", "url": "https://www.quora.com/langgraph",
         "snippet": "LangGraph was made by Google."}

WHO = "Who created LangGraph?"
WHEN = "When was LangGraph first released?"


def state_with(sources, plan=(WHO, WHEN)):
    return {"question": "What is LangGraph?", "plan": list(plan), "sources": sources,
            "verdict": "", "feedback": "", "retry_count": 0, "final_report": ""}


def answered(source, quote):
    return {"answered": True, "source": source, "quote": quote}


NOT_ANSWERED = {"answered": False, "source": None, "quote": ""}
NO_CONFLICTS = {"contradictions": []}


def scripted(answers=None, contradictions=NO_CONFLICTS, both_true=False):
    """Stands in for Llama. Replies per sub-question from `answers`, `contradictions` for that check,
    and `both_true` for the double-check of a contradiction."""
    answers = answers or {}
    calls = []

    def fake_ask(prompt, **kwargs):
        calls.append(prompt)
        if prompt.startswith("Question: "):
            sub_question = prompt.splitlines()[0][len("Question: "):]
            reply = answers.get(sub_question, NOT_ANSWERED)
        elif prompt.startswith("Statement A: "):
            reply = both_true if isinstance(both_true, str) else {"both_true": both_true}
        else:
            reply = contradictions
        return reply if isinstance(reply, str) else json.dumps(reply)
    fake_ask.calls = calls
    return fake_ask


# ---------- Is each sub-question answered? ----------

def test_all_answered_with_real_quotes_is_ok():
    ask = scripted({WHO: answered(1, "created by LangChain"), WHEN: answered(2, "first released in 2024")})
    assert verifier(state_with([IBM, GFG]), ask) == {"verdict": "ok", "feedback": ""}


def test_unanswered_sub_question_is_retry_and_named():
    ask = scripted({WHO: answered(1, "created by LangChain")})
    out = verifier(state_with([IBM]), ask)
    assert out["verdict"] == "retry"
    assert out["feedback"] == f"No source answers: '{WHEN}'"


def test_made_up_quote_is_not_counted():
    # Llama says "answered" but its quote isn't in the source: caught
    ask = scripted({WHO: answered(1, "LangGraph was made by Google engineers"), WHEN: answered(2, "first released in 2024")})
    out = verifier(state_with([IBM, GFG]), ask)
    assert out["verdict"] == "retry"
    assert f"No source answers: '{WHO}'" in out["feedback"]


def test_real_quote_with_wrong_source_number_still_counts():
    ask = scripted({WHO: answered(2, "created by LangChain"), WHEN: answered(2, "first released in 2024")})
    assert verifier(state_with([IBM, GFG]), ask)["verdict"] == "ok"


def test_short_exact_answer_counts():
    # Llama answering "Who created LangGraph?" with just "LangChain"
    ask = scripted({WHO: answered(1, "LangChain")})
    assert verifier(state_with([IBM], plan=[WHO]), ask)["verdict"] == "ok"


def test_short_answer_that_just_repeats_the_question_is_not_counted():
    ask = scripted({WHO: answered(1, "LangGraph")})
    assert verifier(state_with([IBM], plan=[WHO]), ask)["verdict"] == "retry"


def test_short_answer_not_in_the_source_is_not_counted():
    ask = scripted({WHO: answered(1, "Google")})
    assert verifier(state_with([IBM], plan=[WHO]), ask)["verdict"] == "retry"


def test_answered_as_text_still_works():
    ask = scripted({WHO: {"answered": "true", "source": "1", "quote": "created by LangChain"}})
    assert verifier(state_with([IBM], plan=[WHO]), ask)["verdict"] == "ok"


def test_one_call_per_sub_question():
    ask = scripted()
    verifier(state_with([IBM], plan=[WHO, WHEN, "What is it for?"]), ask)
    assert sum(1 for p in ask.calls if p.startswith("Question: ")) == 3


# ---------- Do sources contradict each other? ----------

def test_confirmed_contradiction_is_retry_and_names_sources():
    conflict = {"contradictions": [{"sources": [1, 2], "about": "the release year",
                                    "quote_first": "first released in 2024", "quote_second": "first released in 2019"}]}
    ask = scripted({WHEN: answered(1, "first released in 2024")}, conflict)
    out = verifier(state_with([GFG, OTHER], plan=[WHEN]), ask)
    assert out["verdict"] == "retry"
    assert out["feedback"] == "Sources disagree about the release year: 'GfG' vs 'Other'"


def test_contradiction_rejected_by_the_double_check_is_ignored():
    # seen with the real model: two agreeing sources flagged as disagreeing
    conflict = {"contradictions": [{"sources": [1, 2], "about": "creation of LangGraph",
                                    "quote_first": "created by LangChain",
                                    "quote_second": "is used to build agent workflows"}]}
    ask = scripted({WHO: answered(1, "created by LangChain")}, conflict, both_true=True)
    assert verifier(state_with([IBM, GFG], plan=[WHO]), ask) == {"verdict": "ok", "feedback": ""}


def test_unreadable_double_check_is_not_a_contradiction():
    conflict = {"contradictions": [{"sources": [1, 2], "quote_first": "first released in 2024",
                                    "quote_second": "first released in 2019"}]}
    ask = scripted({WHEN: answered(1, "first released in 2024")}, conflict, both_true="no idea")
    assert verifier(state_with([GFG, OTHER], plan=[WHEN]), ask)["verdict"] == "ok"


def test_contradiction_with_made_up_quote_is_ignored():
    conflict = {"contradictions": [{"sources": [1, 2], "about": "who made it",
                                    "quote_first": "created by LangChain", "quote_second": "made by Microsoft"}]}
    ask = scripted({WHO: answered(1, "created by LangChain")}, conflict)
    assert verifier(state_with([IBM, GFG], plan=[WHO]), ask)["verdict"] == "ok"


def test_contradiction_needs_two_different_sources():
    conflict = {"contradictions": [{"sources": [1, 1], "quote_first": "created by LangChain",
                                    "quote_second": "created by LangChain"}]}
    ask = scripted({WHO: answered(1, "created by LangChain")}, conflict)
    assert verifier(state_with([IBM, GFG], plan=[WHO]), ask)["verdict"] == "ok"


def test_no_contradiction_check_with_one_source():
    ask = scripted({WHO: answered(1, "created by LangChain")})
    verifier(state_with([IBM], plan=[WHO]), ask)
    assert len(ask.calls) == 1


# ---------- Untrusted sites and missing sources ----------

def test_untrusted_sources_are_not_sent_to_llama():
    ask = scripted({WHO: answered(1, "created by LangChain")})
    verifier(state_with([IBM, FORUM], plan=[WHO]), ask)
    assert all("Google" not in p for p in ask.calls)


def test_only_untrusted_sources_is_retry_without_asking_llama():
    ask = scripted()
    out = verifier(state_with([FORUM]), ask)
    assert out["verdict"] == "retry"
    assert ask.calls == []


def test_no_sources_is_retry():
    assert verifier(state_with([]), scripted())["verdict"] == "retry"


# ---------- When Llama's reply can't be read ----------

def test_unreadable_reply_is_not_counted_as_a_problem():
    ask = scripted({WHO: "Sure! Here is my answer..."}, "not json")
    assert verifier(state_with([IBM, GFG], plan=[WHO]), ask) == {"verdict": "ok", "feedback": ""}


def test_empty_plan_uses_the_question():
    out = verifier(state_with([IBM], plan=()), scripted())
    assert out["feedback"] == "No source answers: 'What is LangGraph?'"


# ---------- Helpers ----------

def test_quote_matching_ignores_capitals_and_punctuation():
    assert quote_found("Created by LangChain!", IBM)
    assert not quote_found("made by Google", IBM)
    assert not quote_found("", IBM)


def test_untrusted_sites():
    assert is_untrusted("https://www.quora.com/abc")
    assert is_untrusted("https://old.reddit.com/r/x")
    assert not is_untrusted("https://www.ibm.com/think")
    assert not is_untrusted("https://notreddit.com/page")


# ---------- Trust levels ----------

BLOG = {"title": "Blog", "url": "https://someone.blogspot.com/langgraph",
        "snippet": "LangGraph was created by LangChain and first released in 2024."}
FAKE_NEWS = {"title": "Fake", "url": "https://www.naturalnews.com/langgraph",
             "snippet": "LangGraph was made by Google."}


def test_trust_levels():
    assert trust_level("https://www.nih.gov/health") == "trusted"
    assert trust_level("https://www.swinburne.edu.au/research") == "trusted"
    assert trust_level("https://www.who.int/news") == "trusted"
    assert trust_level("https://www.ibm.com/think") == "trusted"
    assert trust_level("https://www.geeksforgeeks.org/langgraph") == "normal"
    assert trust_level("https://someone.blogspot.com/post") == "doubtful"
    assert trust_level("https://medium.com/@someone/post") == "doubtful"
    assert trust_level("https://cheap-answers.xyz/page") == "doubtful"
    assert trust_level("http://example.org/page") == "doubtful"            # no https
    assert trust_level("https://example.org/forum/thread-1") == "doubtful"
    assert trust_level("https://www.naturalnews.com/story") == "blocked"
    assert trust_level("https://askai.glarity.app/q/123") == "blocked"
    assert trust_level("https://m.facebook.com/post") == "blocked"
    assert trust_level("") == "blocked"
    assert trust_level("https://fakegov.com.gov.example.org") == "normal"   # ".gov" has to be the real ending


def test_misinformation_site_is_not_sent_to_llama():
    ask = scripted({WHO: answered(1, "created by LangChain")})
    verifier(state_with([IBM, FAKE_NEWS], plan=[WHO]), ask)
    assert all("made by Google" not in p for p in ask.calls)


def test_answer_only_from_a_doubtful_source_is_not_counted():
    ask = scripted({WHO: answered(1, "created by LangChain")})
    out = verifier(state_with([BLOG], plan=[WHO]), ask)
    assert out == {"verdict": "retry", "feedback": f"No source answers: '{WHO}'"}


def test_doubtful_source_is_fine_when_a_better_one_says_the_same():
    # the quote is in both; the trusted one counts even if Llama names the blog
    ask = scripted({WHO: answered(2, "created by LangChain")})
    assert verifier(state_with([BLOG, IBM], plan=[WHO]), ask)["verdict"] == "ok"


def test_trusted_sources_are_listed_first():
    ask = scripted({WHO: answered(1, "created by LangChain")})
    verifier(state_with([BLOG, GFG, IBM], plan=[WHO]), ask)
    prompt = ask.calls[0]
    assert prompt.index("[1] IBM") < prompt.index("[2] GfG") < prompt.index("[3] Blog")


def test_doubtful_sources_are_left_out_of_the_contradiction_check():
    ask = scripted({WHEN: answered(1, "first released in 2024")})
    verifier(state_with([GFG, BLOG, OTHER], plan=[WHEN]), ask)
    contradiction_prompts = [p for p in ask.calls if p.startswith("Sources:")]
    assert contradiction_prompts and "Blog" not in contradiction_prompts[0]


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} passed")