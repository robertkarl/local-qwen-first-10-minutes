"""Binary pass/fail scorer for tool-calling benchmarks.

v1 scoring: A task scores 1 if the model returned a tool_calls array,
the first tool name matches exactly, and all expected arguments are
present with exact value match. Otherwise 0.
"""

import json


def score_task(expected: dict, response: dict) -> int:
    """Score a single task response.

    Args:
        expected: Dict with "tool" (str) and "arguments" (dict).
        response: Raw chat completion response dict (OpenAI format).

    Returns:
        1 for pass, 0 for fail.
    """
    try:
        tool_calls = response["choices"][0]["message"].get("tool_calls")
    except (KeyError, IndexError, TypeError):
        return 0

    if not tool_calls:
        return 0

    call = tool_calls[0]["function"]

    if call["name"] != expected["tool"]:
        return 0

    try:
        actual_args = json.loads(call["arguments"]) if isinstance(call["arguments"], str) else call["arguments"]
    except (json.JSONDecodeError, TypeError):
        return 0

    for key, value in expected["arguments"].items():
        if key not in actual_args or actual_args[key] != value:
            return 0

    return 1
