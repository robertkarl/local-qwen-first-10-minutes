"""Task execution engine for benchmark harness.

Routes requests to local models (via llama-swap) or cloud APIs (Anthropic, OpenAI).
Handles timeouts (60s), retries on timeout (once), exponential backoff on 429.
"""

import json
import os
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

import httpx

from bench.scorer import score_task

TIMEOUT_SECONDS = 60
MAX_RETRIES_429 = 3
LLAMA_SWAP_BASE = "http://localhost:8080/v1"


@dataclass
class ModelConfig:
    base_url: str
    api_key: str
    is_cloud: bool
    provider: str  # "local", "openai", "anthropic"


@dataclass
class TaskResult:
    task_name: str
    model: str
    score: int
    latency_ms: int
    response: dict | None
    expected: dict
    error: str | None
    timestamp: str

    def to_dict(self) -> dict:
        return asdict(self)


def get_client_for_model(model: str) -> ModelConfig:
    """Determine endpoint config based on model name prefix."""
    if model.startswith("claude-"):
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError(
                "ANTHROPIC_API_KEY environment variable required for Claude models"
            )
        return ModelConfig(
            base_url="https://api.anthropic.com/v1",
            api_key=key,
            is_cloud=True,
            provider="anthropic",
        )
    elif model.startswith("gpt-"):
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ValueError(
                "OPENAI_API_KEY environment variable required for GPT models"
            )
        return ModelConfig(
            base_url="https://api.openai.com/v1",
            api_key=key,
            is_cloud=True,
            provider="openai",
        )
    else:
        # Local model via llama-swap
        return ModelConfig(
            base_url=LLAMA_SWAP_BASE,
            api_key="not-needed",
            is_cloud=False,
            provider="local",
        )


def _call_openai_api(
    model: str,
    messages: list[dict],
    tools: list[dict],
    config: ModelConfig,
) -> dict:
    """Make a chat completion request using the OpenAI-compatible API.

    For Anthropic models, uses the Anthropic SDK instead.
    """
    if config.provider == "anthropic":
        return _call_anthropic_api(model, messages, tools, config)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.api_key}",
    }
    payload = {
        "model": model,
        "messages": messages,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        resp = client.post(
            f"{config.base_url}/chat/completions",
            headers=headers,
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()


def _call_anthropic_api(
    model: str,
    messages: list[dict],
    tools: list[dict],
    config: ModelConfig,
) -> dict:
    """Call Anthropic API and convert response to OpenAI format for uniform scoring."""
    import anthropic

    client = anthropic.Anthropic(api_key=config.api_key)

    # Convert OpenAI tool format to Anthropic format
    anthropic_tools = []
    for tool in tools:
        fn = tool["function"]
        anthropic_tools.append(
            {
                "name": fn["name"],
                "description": fn.get("description", ""),
                "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
            }
        )

    response = client.messages.create(
        model=model,
        max_tokens=1024,
        messages=messages,
        tools=anthropic_tools if anthropic_tools else anthropic.NOT_GIVEN,
    )

    # Convert to OpenAI-compatible format for uniform scoring
    tool_calls = []
    for block in response.content:
        if block.type == "tool_use":
            tool_calls.append(
                {
                    "id": block.id,
                    "type": "function",
                    "function": {
                        "name": block.name,
                        "arguments": json.dumps(block.input),
                    },
                }
            )

    return {
        "id": response.id,
        "choices": [
            {
                "message": {
                    "tool_calls": tool_calls if tool_calls else None,
                    "content": next(
                        (b.text for b in response.content if b.type == "text"),
                        None,
                    ),
                }
            }
        ],
    }


def run_task(task: dict, model: str) -> TaskResult:
    """Execute a single benchmark task against a model.

    Args:
        task: Task dict with keys: name, prompt, tools, expected.
        model: Model name string.

    Returns:
        TaskResult with score, latency, and full response.
    """
    config = get_client_for_model(model)
    messages = [{"role": "user", "content": task["prompt"]}]
    ts = datetime.now(timezone.utc).isoformat()

    # Try with one retry on timeout
    for attempt in range(2):
        try:
            start = time.monotonic()
            response = _call_openai_api(model, messages, task["tools"], config)
            elapsed_ms = int((time.monotonic() - start) * 1000)

            return TaskResult(
                task_name=task["name"],
                model=model,
                score=score_task(task["expected"], response),
                latency_ms=elapsed_ms,
                response=response,
                expected=task["expected"],
                error=None,
                timestamp=ts,
            )

        except TimeoutError:
            if attempt == 0:
                continue  # retry once
            return TaskResult(
                task_name=task["name"],
                model=model,
                score=0,
                latency_ms=TIMEOUT_SECONDS * 1000,
                response=None,
                expected=task["expected"],
                error="Request timed out after retry",
                timestamp=ts,
            )

        except httpx.TimeoutException:
            if attempt == 0:
                continue
            return TaskResult(
                task_name=task["name"],
                model=model,
                score=0,
                latency_ms=TIMEOUT_SECONDS * 1000,
                response=None,
                expected=task["expected"],
                error="Request timed out after retry",
                timestamp=ts,
            )

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                return _handle_rate_limit(task, model, messages, config, ts)
            elif e.response.status_code == 401:
                return TaskResult(
                    task_name=task["name"],
                    model=model,
                    score=0,
                    latency_ms=0,
                    response=None,
                    expected=task["expected"],
                    error=f"Authentication failed (401) for {model}",
                    timestamp=ts,
                )
            elif e.response.status_code == 502:
                return TaskResult(
                    task_name=task["name"],
                    model=model,
                    score=0,
                    latency_ms=0,
                    response=None,
                    expected=task["expected"],
                    error=f"Model failed to load (502) for {model}",
                    timestamp=ts,
                )
            else:
                return TaskResult(
                    task_name=task["name"],
                    model=model,
                    score=0,
                    latency_ms=0,
                    response=None,
                    expected=task["expected"],
                    error=f"HTTP {e.response.status_code}: {e.response.text[:200]}",
                    timestamp=ts,
                )

        except Exception as e:
            return TaskResult(
                task_name=task["name"],
                model=model,
                score=0,
                latency_ms=0,
                response=None,
                expected=task["expected"],
                error=str(e),
                timestamp=ts,
            )

    # Should not reach here, but safety net
    return TaskResult(
        task_name=task["name"],
        model=model,
        score=0,
        latency_ms=0,
        response=None,
        expected=task["expected"],
        error="Unexpected runner state",
        timestamp=ts,
    )


def _handle_rate_limit(
    task: dict,
    model: str,
    messages: list[dict],
    config: ModelConfig,
    ts: str,
) -> TaskResult:
    """Exponential backoff on 429, up to MAX_RETRIES_429 attempts."""
    for retry in range(MAX_RETRIES_429):
        wait = 2 ** retry  # 1, 2, 4 seconds
        time.sleep(wait)
        try:
            start = time.monotonic()
            response = _call_openai_api(model, messages, task["tools"], config)
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return TaskResult(
                task_name=task["name"],
                model=model,
                score=score_task(task["expected"], response),
                latency_ms=elapsed_ms,
                response=response,
                expected=task["expected"],
                error=None,
                timestamp=ts,
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code != 429:
                return TaskResult(
                    task_name=task["name"],
                    model=model,
                    score=0,
                    latency_ms=0,
                    response=None,
                    expected=task["expected"],
                    error=f"HTTP {e.response.status_code} during rate limit retry",
                    timestamp=ts,
                )
            # Still 429, continue backoff

    return TaskResult(
        task_name=task["name"],
        model=model,
        score=0,
        latency_ms=0,
        response=None,
        expected=task["expected"],
        error="Rate limited (429) after max retries",
        timestamp=ts,
    )
