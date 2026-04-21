"""Tests for the task runner.

Uses mocked HTTP to avoid hitting real endpoints.
"""

import json
from unittest.mock import patch, MagicMock

import pytest

from bench.runner import (
    run_task,
    get_client_for_model,
    ModelConfig,
    TaskResult,
)


def _mock_completion(tool_name, tool_args):
    """Create a mock ChatCompletion-like response dict."""
    return {
        "id": "chatcmpl-test",
        "choices": [
            {
                "message": {
                    "tool_calls": [
                        {
                            "id": "call_test",
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": json.dumps(tool_args),
                            },
                        }
                    ]
                }
            }
        ],
    }


def _mock_text_completion(text):
    """Create a mock completion with no tool calls."""
    return {
        "id": "chatcmpl-test",
        "choices": [
            {
                "message": {
                    "content": text,
                    "tool_calls": None,
                }
            }
        ],
    }


class TestModelConfig:
    def test_local_model(self):
        cfg = get_client_for_model("qwen2.5-7b-instruct")
        assert cfg.base_url == "http://localhost:8080/v1"
        assert cfg.api_key == "not-needed"
        assert cfg.is_cloud is False

    def test_claude_model(self):
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-ant-test"}):
            cfg = get_client_for_model("claude-sonnet-4-6")
        assert cfg.is_cloud is True
        assert cfg.provider == "anthropic"

    def test_gpt_model(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-test"}):
            cfg = get_client_for_model("gpt-4o")
        assert cfg.is_cloud is True
        assert cfg.provider == "openai"

    def test_claude_model_missing_key(self):
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
                get_client_for_model("claude-sonnet-4-6")

    def test_gpt_model_missing_key(self):
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError, match="OPENAI_API_KEY"):
                get_client_for_model("gpt-4o")


class TestRunTask:
    def test_successful_tool_call(self):
        task = {
            "name": "simple_calc",
            "prompt": "What is 2+2?",
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "calculator",
                        "description": "Evaluate a math expression",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "expression": {"type": "string"}
                            },
                            "required": ["expression"],
                        },
                    },
                }
            ],
            "expected": {"tool": "calculator", "arguments": {"expression": "2+2"}},
        }

        mock_response = _mock_completion("calculator", {"expression": "2+2"})

        with patch("bench.runner._call_openai_api") as mock_call:
            mock_call.return_value = mock_response
            result = run_task(task, "qwen2.5-7b-instruct")

        assert isinstance(result, TaskResult)
        assert result.score == 1
        assert result.task_name == "simple_calc"
        assert result.model == "qwen2.5-7b-instruct"
        assert result.latency_ms >= 0

    def test_failed_tool_call(self):
        task = {
            "name": "simple_calc",
            "prompt": "What is 2+2?",
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "calculator",
                        "description": "Evaluate a math expression",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "expression": {"type": "string"}
                            },
                            "required": ["expression"],
                        },
                    },
                }
            ],
            "expected": {"tool": "calculator", "arguments": {"expression": "2+2"}},
        }

        mock_response = _mock_text_completion("The answer is 4.")

        with patch("bench.runner._call_openai_api") as mock_call:
            mock_call.return_value = mock_response
            result = run_task(task, "qwen2.5-7b-instruct")

        assert result.score == 0

    def test_timeout_returns_error_result(self):
        task = {
            "name": "timeout_test",
            "prompt": "slow task",
            "tools": [],
            "expected": {"tool": "calculator", "arguments": {"expression": "2+2"}},
        }

        with patch("bench.runner._call_openai_api") as mock_call:
            mock_call.side_effect = TimeoutError("Request timed out")
            result = run_task(task, "qwen2.5-7b-instruct")

        assert result.score == 0
        assert result.error is not None
        assert "timed out" in result.error.lower() or "timeout" in result.error.lower()


class TestTaskResultSerialization:
    def test_to_dict(self):
        result = TaskResult(
            task_name="test",
            model="qwen2.5-7b-instruct",
            score=1,
            latency_ms=150,
            response={"choices": []},
            expected={"tool": "calc", "arguments": {}},
            error=None,
            timestamp="2026-04-21T12:00:00",
        )
        d = result.to_dict()
        assert d["task_name"] == "test"
        assert d["score"] == 1
        assert d["latency_ms"] == 150
        # Should be JSON-serializable
        json.dumps(d)
