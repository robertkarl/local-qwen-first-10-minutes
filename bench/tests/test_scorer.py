"""Tests for binary pass/fail scorer.

Scoring rules (v1):
- Score 1 if: response has tool_calls, tool name matches exactly,
  all expected args present with exact value match.
- Score 0 otherwise.
"""

from bench.scorer import score_task


def _make_response(tool_calls):
    """Build a minimal chat completion response dict with tool_calls."""
    if tool_calls is None:
        # Model returned plain text, no tool calls
        return {
            "choices": [
                {
                    "message": {
                        "content": "I can help with that.",
                        "tool_calls": None,
                    }
                }
            ]
        }
    return {
        "choices": [
            {
                "message": {
                    "tool_calls": [
                        {
                            "function": {
                                "name": tc["name"],
                                "arguments": tc["arguments"],
                            }
                        }
                        for tc in tool_calls
                    ]
                }
            }
        ]
    }


class TestScorerExactMatch:
    def test_correct_tool_and_args(self):
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(
            [{"name": "calculator", "arguments": '{"expression": "2+2"}'}]
        )
        assert score_task(expected, response) == 1

    def test_correct_tool_multiple_args(self):
        expected = {
            "tool": "search",
            "arguments": {"query": "python", "limit": 10},
        }
        response = _make_response(
            [{"name": "search", "arguments": '{"query": "python", "limit": 10}'}]
        )
        assert score_task(expected, response) == 1


class TestScorerWrongTool:
    def test_wrong_tool_name(self):
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(
            [{"name": "search", "arguments": '{"expression": "2+2"}'}]
        )
        assert score_task(expected, response) == 0

    def test_tool_name_case_sensitive(self):
        expected = {"tool": "Calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(
            [{"name": "calculator", "arguments": '{"expression": "2+2"}'}]
        )
        assert score_task(expected, response) == 0


class TestScorerWrongArgs:
    def test_right_tool_wrong_arg_value(self):
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(
            [{"name": "calculator", "arguments": '{"expression": "3+3"}'}]
        )
        assert score_task(expected, response) == 0

    def test_right_tool_missing_arg(self):
        expected = {
            "tool": "search",
            "arguments": {"query": "python", "limit": 10},
        }
        response = _make_response(
            [{"name": "search", "arguments": '{"query": "python"}'}]
        )
        assert score_task(expected, response) == 0

    def test_right_tool_extra_arg_still_passes(self):
        """Extra args in response are OK — we only check expected args exist."""
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(
            [
                {
                    "name": "calculator",
                    "arguments": '{"expression": "2+2", "format": "decimal"}',
                }
            ]
        )
        assert score_task(expected, response) == 1


class TestScorerNoToolCall:
    def test_no_tool_calls_in_response(self):
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(None)
        assert score_task(expected, response) == 0

    def test_empty_tool_calls_list(self):
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response([])
        assert score_task(expected, response) == 0


class TestScorerEdgeCases:
    def test_numeric_arg_type_coercion(self):
        """Integer in expected, same integer in response JSON — should match."""
        expected = {"tool": "search", "arguments": {"limit": 10}}
        response = _make_response(
            [{"name": "search", "arguments": '{"limit": 10}'}]
        )
        assert score_task(expected, response) == 1

    def test_string_vs_number_mismatch(self):
        """String '10' != integer 10."""
        expected = {"tool": "search", "arguments": {"limit": "10"}}
        response = _make_response(
            [{"name": "search", "arguments": '{"limit": 10}'}]
        )
        assert score_task(expected, response) == 0

    def test_malformed_arguments_json(self):
        """If arguments field is not valid JSON, score 0."""
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "calculator",
                                    "arguments": "not json{{{",
                                }
                            }
                        ]
                    }
                }
            ]
        }
        assert score_task(expected, response) == 0

    def test_multiple_tool_calls_first_checked(self):
        """When model returns multiple tool_calls, check the first one."""
        expected = {"tool": "calculator", "arguments": {"expression": "2+2"}}
        response = _make_response(
            [
                {"name": "calculator", "arguments": '{"expression": "2+2"}'},
                {"name": "search", "arguments": '{"query": "math"}'},
            ]
        )
        assert score_task(expected, response) == 1
