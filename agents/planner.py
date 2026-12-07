import json

from state import State
from llm import ask


SYSTEM_PROMPT = """
Planning Agent in a multi-agent research system.
Break the user's research question into 3 to 5 clear, specific, distinct
sub-questions that can be investigated through web research.
Return valid JSON in exactly this format, with plain text strings only:
{"plan": ["first sub-question?", "second sub-question?", "third sub-question?"]}
"""


def _parse_plan(response):
    """Parse and validate the JSON plan returned by the LLM."""
    if not isinstance(response, str):
        raise ValueError("The Planner received a non-text response.")

    try:
        data = json.loads(response)
    except json.JSONDecodeError as error:
        raise ValueError("The Planner received invalid JSON.") from error

    if not isinstance(data, dict):
        raise ValueError("The planning response must be a JSON object.")

    plan = data.get("plan")
    if plan is None:
        # Small models sometimes use another key name.
        for key in ("sub_questions", "subquestions", "questions"):
            if isinstance(data.get(key), list):
                plan = data[key]
                break
    if not isinstance(plan, list):
        raise ValueError("The planning response must contain a 'plan' list.")

    clean_plan = []
    seen = set()
    for item in plan:
        if isinstance(item, dict):
            # Small models sometimes return {"question": "..."} instead of a string.
            item = next((v for v in item.values() if isinstance(v, str)), None)
        if not isinstance(item, str):
            continue
        sub_question = item.strip()
        key = sub_question.casefold()
        if sub_question and key not in seen:
            clean_plan.append(sub_question)
            seen.add(key)

    if not 3 <= len(clean_plan) <= 5:
        raise ValueError(
            f"The Planner needs 3 to 5 distinct questions; got {len(clean_plan)}."
        )
    return clean_plan


def planner(state: State, ask_fn=ask) -> dict:
    """Generate a research plan, retrying once if the first response is invalid."""
    question = state["question"].strip()
    if not question:
        raise ValueError("The user's research question is empty.")

    prompt = f"""
Original research question:
{question}

Create 3 to 5 distinct, useful research sub-questions.
Return only this JSON object, with plain text strings in the list:
{{"plan": ["sub-question 1", "sub-question 2", "sub-question 3"]}}
"""

    last_error = None
    for attempt in range(2):
        try:
            response = ask_fn(
                prompt,
                system=SYSTEM_PROMPT,
                json_mode=True,
                temperature=0,
            )
            plan = _parse_plan(response)
            print(f"[planner] Generated {len(plan)} sub-questions")
            for index, sub_question in enumerate(plan, start=1):
                print(f"[planner] {index}. {sub_question}")
            return {"plan": plan}
        except (ValueError, TypeError) as error:
            last_error = error
            print(f"[planner] Attempt {attempt + 1} failed: {error}")
            prompt += (
                "\nYour previous response was invalid. Return valid JSON with "
                "3 to 5 distinct research questions in the 'plan' list."
            )

    raise ValueError(f"Planner failed after 2 attempts: {last_error}")
