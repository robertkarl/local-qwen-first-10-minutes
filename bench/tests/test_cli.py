"""Tests for CLI: suite loading, model parsing, output formatting."""

import pytest

from bench.cli import load_suite, parse_models, print_comparison_table
from bench.runner import TaskResult


class TestLoadSuite:
    def test_load_basic_suite(self):
        suite = load_suite("basic")
        assert suite["suite"] == "basic"
        assert len(suite["tasks"]) >= 5
        # Each task has required fields
        for task in suite["tasks"]:
            assert "name" in task
            assert "prompt" in task
            assert "tools" in task
            assert "expected" in task
            assert "tool" in task["expected"]
            assert "arguments" in task["expected"]

    def test_load_nonexistent_suite(self):
        with pytest.raises(SystemExit):
            load_suite("nonexistent_suite_xyz")


class TestParseModels:
    def test_single_model(self):
        assert parse_models("qwen2.5-7b-instruct") == ["qwen2.5-7b-instruct"]

    def test_multiple_models(self):
        result = parse_models("qwen2.5-7b-instruct,claude-sonnet-4-6,gpt-4o")
        assert result == ["qwen2.5-7b-instruct", "claude-sonnet-4-6", "gpt-4o"]

    def test_whitespace_handling(self):
        result = parse_models(" qwen2.5-7b-instruct , gpt-4o ")
        assert result == ["qwen2.5-7b-instruct", "gpt-4o"]

    def test_empty_string(self):
        with pytest.raises(SystemExit):
            parse_models("")


class TestComparisonTable:
    def test_prints_table(self, capsys):
        results = {
            "model-a": [
                TaskResult(
                    task_name="task1",
                    model="model-a",
                    score=1,
                    latency_ms=100,
                    response={},
                    expected={"tool": "calc", "arguments": {}},
                    error=None,
                    timestamp="2026-04-21T12:00:00",
                ),
                TaskResult(
                    task_name="task2",
                    model="model-a",
                    score=0,
                    latency_ms=200,
                    response={},
                    expected={"tool": "calc", "arguments": {}},
                    error=None,
                    timestamp="2026-04-21T12:00:00",
                ),
            ],
        }
        print_comparison_table(results)
        captured = capsys.readouterr()
        assert "task1" in captured.out
        assert "task2" in captured.out
        assert "PASS" in captured.out
        assert "FAIL" in captured.out
        assert "1/2" in captured.out

    def test_empty_results(self, capsys):
        print_comparison_table({})
        captured = capsys.readouterr()
        assert captured.out == ""
