---
status: IMPLEMENTING
planning_mode: BUILDER
design_doc: /Users/robertkarl/.gauntlette/designs/tools/main-design-20260421-121500.md
---
# Local LLM Tool-Calling Benchmark Framework

Created by /gauntlette-start on 2026-04-21
Branch: main | Repo: tools
Design doc: /Users/robertkarl/.gauntlette/designs/tools/main-design-20260421-121500.md

## Problem Statement

No good way to run identical tool-calling tasks against local models and cloud models and get honest, comparable results. Current Ollama setup is opaque (unexplained model-swap hangs, no visibility into loading). Need a clean, controllable local inference stack plus a benchmark harness that produces apples-to-oranges-but-honest comparisons.

## Vision

Run `bench run --suite basic --models qwen3.5-9b,claude-sonnet-4-6,gpt-4o` and get a table showing per-task tool-calling correctness, latency, and cost for each model. OpenCode serves double duty: interactive agent for daily use AND a reproducible benchmark instrument — "same task, same codebase, same publicly available harness, different models" is a comparison anyone can replicate.

The infrastructure layer (llama-swap + llama-server) replaces Ollama entirely. Ollama's opaque model loading and unexplained swap hangs made local inference untrustable. This stack gives full visibility and control over inference parameters, GPU memory allocation, and model loading — which are themselves useful data points for the benchmarking product.

## Planning Mode

BUILDER — This is an experimentation platform that feeds into a product (agent benchmarking/comparison framework). The interview focused on sharpening the scope to a usable first version rather than running product-market fit interrogation.

## Feature Spec

### Infrastructure Layer
- **llama-swap** on port 8080, managing llama-server instances
- **llama-server** (from Homebrew llama.cpp) as the inference backend
- **Qwen 3.5 9B Q5_K_M GGUF** downloaded from Hugging Face
- Config YAML mapping model names to llama-server launch commands

### Interactive Agent
- **OpenCode** installed (`go install` or `npx`), configured to point at `http://localhost:8080/v1`
- Built-in tools: file read/write, shell exec, code search
- Used for subjective evaluation and daily interactive use

### Benchmark Harness (Python)
- CLI tool (e.g., `bench`) that:
  - Defines tool schemas in JSON (calculator, file operations, web search mock, etc.)
  - Loads task suites from YAML/JSON files
  - Sends identical tool-calling prompts to N endpoints (local via llama-swap, cloud via API keys)
  - Logs full request/response JSON per task per model
  - Scores tool-call correctness (did it call the right tool? right args? right sequence?)
  - Outputs comparison table (terminal) and structured JSON

### Cleanup
- Remove Ollama entirely (brew uninstall, delete ~/.ollama)
- Remove Open WebUI (docker stop/rm, volume prune)

## Scope

| Item | Decision | Effort | Why |
|------|----------|--------|-----|
| llama-swap + llama-server setup | ACCEPTED | S | Core infrastructure, blocks everything else |
| GGUF download from HuggingFace | ACCEPTED | S | Need clean model files, not Ollama blobs |
| OpenCode installation + config | ACCEPTED | S | Reproducible benchmark instrument + interactive agent |
| Python benchmark harness | ACCEPTED | M | Core deliverable — honest model comparison |
| Basic scoring (binary pass/fail) | ACCEPTED | S | Binary exact-match on tool name + args. Extend to weighted after 50+ runs. |
| 5-10 initial benchmark tasks | ACCEPTED | S | Minimum viable task suite |
| Cloud API integration (Claude/GPT) | ACCEPTED | S | Wire in from start, secondary priority |
| Ollama + Open WebUI removal | ACCEPTED | S | Clean break, free resources |
| Web UI for results | DEFERRED | M | Terminal table + JSON is enough for v1 |
| Multi-turn conversation benchmarks | DEFERRED | L | Single-turn tool-calling first |
| Automated CI/regression | DEFERRED | M | Manual runs for now |
| Model leaderboard | DEFERRED | L | Future product feature |

## Resolved Decisions

| Decision | Why | Rejected |
|----------|-----|----------|
| Replace Ollama entirely | Opaque model loading, unexplained swap hangs, no control over inference params | Keep Ollama alongside, use Ollama as backend |
| Download fresh GGUFs | Ollama blob format is not standard GGUF, fragile to depend on | Reuse Ollama blobs with symlinks |
| Custom Python harness for benchmarks | Need full control over prompts, tool schemas, and scoring for honest comparison | Use OpenCode/Goose as benchmark runner (confounding layer) |
| OpenCode for interactive use + benchmarking | Closest to Claude Code UX, uses OpenAI tool-calling API, Go binary. Also serves as a reproducible benchmark harness — same task on same codebase with different models is a comparison others can replicate. | Goose (also good, less familiar), Aider (no tool-calling API) |
| Approach C (harness + interactive) | Best of both worlds: controlled benchmarks AND usable daily agent | A-only (no interactive), B-only (poor metrics) |
| Binary scoring for v1 | Simplest unambiguous scoring. Extend to weighted after 50+ runs reveal where binary hides signal. | Weighted scoring from day 1 (premature without data) |
| Stop-verify-nuke Ollama order | Verify llama-server works before destroying Ollama. Prevents "did the GGUF download correctly?" debugging. | Nuke first (original plan), keep both running (messy) |
| Results as timestamped JSON files | Never overwrite prior runs. Enables re-scoring with future weighted scorer. | Single results file (lossy), database (over-engineered) |
| API keys via env vars only | No .env in repo, no config file with secrets. .gitignore includes .env* as defense-in-depth. | .env file, config.yaml with keys |

## Codebase Health

STATUS: ABANDONED (empty directory, fresh start)

- Stack: Python (benchmark harness), Go (OpenCode, llama-swap — installed binaries)
- Structure: N/A — creating from scratch
- Test coverage: N/A
- Documentation: N/A
- Dependency freshness: N/A — will use latest
- Git hygiene: No repo yet — will initialize

## Relevant Code

Starting from scratch in `/Users/robertkarl/Code/tools`. No existing code.

Key external files:
- llama-server binary: `/opt/homebrew/bin/llama-server`
- llama.cpp Homebrew install: `/opt/homebrew/Cellar/llama.cpp/8190`
- Ollama models (to be deleted): `~/.ollama/models/`
- Open WebUI Docker volume: `/var/lib/docker/volumes/open-webui/_data`

## Relevant Design History

None. First design for this repo.

## Open Wounds

- llama.cpp build 8190 is behind current (8680). May need upgrade for Qwen 3.5 support.
- Open WebUI container has been running for 6 weeks, consuming resources.
- Ollama is running as a background service, will fight llama-server for GPU memory.
- 18GB unified memory on M3 Pro is tight for 9B Q5_K_M (~6-7GB weights + KV cache). Memory pressure behavior under load is expected and is itself useful benchmark data — not a blocker.
- Model names must match exactly across llama-swap config.yaml, bench CLI --models args, and task suite YAML. No single source of truth — keep names consistent manually or have bench CLI read llama-swap config to discover local models.

## Tech Debt

N/A — fresh project.

## Out of Scope

- Web UI for benchmark results (v1 is terminal + JSON)
- Multi-turn conversation benchmarks
- Model leaderboard / hosted comparison
- Automated CI/regression runs
- Fine-tuning or training
- RAG or embedding benchmarks (future)

## Architecture

### Mermaid: Architecture

```mermaid
flowchart TD
    subgraph Clients
        B[bench CLI<br/>Python harness]
        O[OpenCode<br/>Interactive agent]
    end

    subgraph "Local Inference"
        S{llama-swap :8080}
        L[llama-server<br/>one model at a time]
        G[GGUF files<br/>~/models/*.gguf]
    end

    subgraph "Cloud APIs"
        AN[Anthropic API]
        OA[OpenAI API]
    end

    subgraph Storage
        T[Task suites<br/>bench/tasks/*.yaml]
        R[Results<br/>results/TIMESTAMP_SUITE_MODEL.json]
    end

    B -->|local models| S
    O -->|local models| S
    B -->|model=claude-*| AN
    B -->|model=gpt-*| OA
    S --> L
    L --> G
    B --> T
    B --> R
```

### Mermaid: Data Flow (Benchmark Run)

```mermaid
sequenceDiagram
    participant CLI as bench CLI
    participant LS as llama-swap :8080
    participant Cloud as Cloud API
    participant Disk as Results JSON

    CLI->>CLI: Load task suite YAML
    loop For each model
        loop For each task
            alt Local model
                CLI->>LS: POST /v1/chat/completions<br/>(tools + prompt)
                Note over LS: May cold-start model<br/>(5-30s swap time)
                LS-->>CLI: tool_calls response
            else Cloud model
                CLI->>Cloud: POST /chat/completions
                Cloud-->>CLI: tool_calls response
            end
            CLI->>CLI: Score: binary pass/fail<br/>(tool name + args exact match)
            CLI->>Disk: Append to results JSON
        end
    end
    CLI->>CLI: Generate comparison table
```

### ASCII: Architecture

```
    bench CLI (Python)              OpenCode (Go)
    ┌──────────────┐               ┌──────────────┐
    │ Task runner   │               │ Interactive   │
    │ Scorer        │               │ agent         │
    │ Results JSON  │               │ File/shell    │
    └──────┬───────┘               └──────┬───────┘
           │                               │
           │  ┌────────────────────────────┘
           │  │
    ┌──────▼──▼──────┐
    │  llama-swap     │  Proxy, one model loaded at a time
    │  :8080          │  Hot-swaps on model= parameter
    └───────┬────────┘
            │
    ┌───────▼────────┐
    │  llama-server   │  Single instance, single GGUF
    │  (Homebrew)     │  recommendedMaxWorkingSetSize: 12.6GB
    └───────┬────────┘
            │
    ┌───────▼────────┐
    │  ~/models/      │  Qwen 3.5 9B Q5_K_M (~6.5GB)
    │  *.gguf         │  (future: more models)
    └────────────────┘

    Cloud path (bench CLI only):
    bench CLI ──► Anthropic API (ANTHROPIC_API_KEY)
    bench CLI ──► OpenAI API (OPENAI_API_KEY)
```

### Failure Matrix

| Component | Failure Mode | User Sees | Mitigation |
|-----------|-------------|-----------|------------|
| llama-swap | Model cold-start during swap | 5-30s hang on first request after model change | bench CLI: 60s timeout per request, retry once after timeout |
| llama-swap | Process not running | Connection refused on :8080 | bench CLI: fail fast with "llama-swap not reachable on :8080" |
| llama-server | OOM on 9B model | llama-server crashes, llama-swap returns 502 | bench CLI: catch 502, log as "model failed to load", skip model |
| llama-server | Malformed tool-call response | JSON parse error or missing tool_calls field | Scorer: treat as binary fail, log raw response for debugging |
| Cloud API | Rate limit (429) | Request rejected | bench CLI: exponential backoff, 3 retries, then skip task with "rate_limited" status |
| Cloud API | Auth failure (401) | Immediate rejection | bench CLI: fail fast for that model, don't waste remaining tasks |
| Cloud API | Network timeout | Hang | bench CLI: 60s timeout for both cloud and local |
| Results dir | Doesn't exist | Write fails | bench CLI: create results/ on startup if missing |
| GGUF file | Corrupt or wrong format | llama-server crashes on load | Detected at step 3 checkpoint (verify serving works) |

### Test Matrix

```
Component        | Happy Path | Error Path | Edge Cases | Integration
─────────────────┼────────────┼────────────┼────────────┼────────────
scorer.py        |     ■      |     ■      |     ■      |     □
  - exact match  |     ■      |            |            |
  - wrong tool   |            |     ■      |            |
  - right tool   |            |            |     ■      |
    wrong args   |            |            |            |
  - no tool_call |            |     ■      |            |
    in response  |            |            |            |
runner.py        |     ■      |     ■      |     □      |     ■
  - local model  |     ■      |     ■      |            |     ■
  - cloud model  |     ■      |     ■      |            |     ■
  - timeout      |            |     ■      |            |
  - retry logic  |            |     ■      |            |
cli.py           |     ■      |     ■      |     □      |     □
  - suite load   |     ■      |     ■      |            |
  - model parse  |     ■      |     ■      |            |
  - output table |     ■      |            |            |
task loading     |     ■      |     ■      |     □      |     □
  - valid YAML   |     ■      |            |            |
  - missing file |            |     ■      |            |
  - bad schema   |            |     ■      |            |

■ = must have for v1    □ = nice to have
```

## Implementation Approaches

### Approach A: Custom Python harness only
Summary: Python CLI for benchmarking. No interactive agent.
Effort: M | Risk: Low | Completeness: 7/10
Reuses: openai SDK, llama-swap

### Approach B: OpenCode/Goose + wrapper
Summary: Existing agent as harness, thin comparison wrapper.
Effort: S | Risk: Medium | Completeness: 5/10
Reuses: OpenCode/Goose, llama-swap

### Approach C: Python harness + OpenCode (CHOSEN)
Summary: Custom benchmark harness + interactive agent. Both share llama-swap.
Effort: M-L | Risk: Low | Completeness: 8/10
Reuses: openai SDK, OpenCode, llama-swap

### Recommended
Approach C — full control over benchmarks AND a usable interactive agent.

## Implementation

### Scoring Definition

**v1: Binary pass/fail.** A task scores 1 if:
- The model returned a tool_calls array (not plain text)
- The tool name matches the expected tool exactly
- All expected arguments are present with correct values (exact string/number match)

Otherwise it scores 0. The full request/response JSON is logged regardless, so weighted scoring can be added later by re-processing logs. Revisit after 50+ benchmark runs if binary scoring hides meaningful differences between models.

### Results Storage Convention

```
results/
  {YYYYMMDD}_{HHMMSS}_{suite}_{model}.json   # per-model result
  {YYYYMMDD}_{HHMMSS}_{suite}_comparison.json # comparison table data
```

Each result file uses JSONL format (one JSON object per line) for crash-safe incremental writes. Each line contains: task name, expected tool call, actual response, binary score, latency_ms, model name, timestamp. Never overwrite — every run creates new timestamped files.

### API Key Configuration

API keys via environment variables only. No `.env` file in repo.
- `ANTHROPIC_API_KEY` — for Claude models
- `OPENAI_API_KEY` — for GPT models
- bench CLI checks for required key before attempting cloud model, fails fast with clear message if missing

`.gitignore` must include `.env*` as defense-in-depth even though we don't create one.

### Files to create:
- `config.yaml` — llama-swap configuration
- `bench/` — Python benchmark harness package
- `bench/__init__.py`
- `bench/cli.py` — CLI entry point
- `bench/runner.py` — Task execution engine (timeout: 60s local, 60s cloud, retry once on timeout, exponential backoff on 429)
- `bench/scorer.py` — Binary pass/fail scoring
- `bench/tasks/` — Task suite definitions (YAML)
- `bench/tasks/basic.yaml` — Initial 5-10 task suite
- `bench/tests/` — Test directory
- `bench/tests/test_scorer.py` — Scorer unit tests (required before implementation per axiom 3)
- `bench/tests/test_runner.py` — Runner tests with mocked HTTP
- `pyproject.toml` — Python project config (use over requirements.txt)
- `README.md`
- `CLAUDE.md`
- `.gitignore`

### Files to modify (system):
- Homebrew: `brew upgrade llama.cpp` (8190 → 8680)
- Install: llama-swap binary (Go, from GitHub releases or `go install`)
- Install: OpenCode
- Remove: Ollama, Open WebUI (after llama-server verified)

### Implementation order:

1. **Stop Ollama** — `launchctl stop` (or `brew services stop ollama`). Do NOT uninstall yet.
2. **Infrastructure** — Upgrade llama.cpp to 8680, install llama-swap, download Qwen 3.5 9B Q5_K_M GGUF to `~/models/`
3. **Config + Verify** — Write llama-swap `config.yaml`, start llama-swap, verify serving works with curl
4. **Nuke Ollama + Open WebUI** — Now that llama-server is verified: `brew uninstall ollama`, `rm -rf ~/.ollama`, docker stop/rm Open WebUI, volume prune
5. **Git init** — Initialize repo, write CLAUDE.md, .gitignore (include `.env*`, `results/`, `*.gguf`, `venv/`)
6. **Interactive agent** — Install OpenCode, configure to point at `:8080/v1`, verify tool-calling works
7. **Benchmark harness** — `python3 -m venv venv && source venv/bin/activate`, write harness. Write scorer tests FIRST, then scorer, then runner tests, then runner, then CLI.
8. **Task suite** — Define 5-10 tool-calling tasks in `bench/tasks/basic.yaml`
9. **First run** — Run benchmarks against local model, wire in one cloud API
10. **Comparison** — Generate first comparison table

### Checkpoints:
1. After step 3: (a) `curl -X POST http://localhost:8080/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"qwen3.5-9b","messages":[{"role":"user","content":"hello"}]}'` returns a valid response. (b) Send a tool-calling request through the full stack (llama-swap → llama-server) with a `tools` array and `tool_choice` param, confirm `tool_calls` appears in the response. This validates that llama-swap passes tool params through and llama-server/Qwen produce structured tool calls.
2. After step 4: `brew list ollama` fails, `docker ps | grep webui` returns nothing
3. After step 6: OpenCode can interactively read a file and run a shell command via llama-swap
4. After step 7: `python -m pytest bench/tests/` passes
5. After step 9: `python -m bench run --suite basic --model qwen3.5-9b` completes and writes to `results/`
6. After step 10: Comparison table with at least 2 models (1 local + 1 cloud) printed to terminal

## Priorities

1. Get llama-swap + llama-server serving Qwen 3.5 9B reliably
2. Build benchmark harness that produces comparable, structured output
3. Wire in cloud API comparison
4. Install and configure OpenCode for interactive use

## Gauntlette Review Report

| Review | Trigger | Runs | Status | Findings |
|--------|---------|------|--------|----------|
| Planning Kickoff | `/gauntlette-start` | 1 | DONE | Builder mode. Approach C chosen: custom Python benchmark harness + OpenCode interactive agent, both on llama-swap. Ollama + Open WebUI to be fully removed. |
| CEO Review | `/gauntlette-ceo-review` | 1 | CLEAR | Scope HOLD. OpenCode justified as reproducible benchmark instrument, not just convenience. 9B Q5_K_M memory pressure is expected data, not a risk. No scope changes. |
| Design Review | `/gauntlette-design-review` | 0 | — | — |
| Engineering Review | `/gauntlette-eng-review` | 1 | CLEAR | Fixed arch diagrams (separate clients, single-model reality). Added failure matrix, test matrix, data flow diagram. Defined binary scoring, results storage convention, API key handling. Reordered: stop-verify-nuke Ollama. |
| Fresh Eyes | `/gauntlette-fresh-eyes` | 1 | CLEAR | 9 findings: 1 critical, 5 important, 3 minor. User accepted 4 (tool-calling checkpoint, cloud timeout, JSONL writes, model-name consistency), skipped 5. |
| Implementation | `/gauntlette-implement` | 1 | DONE | Built Python benchmark harness: scorer (13 tests), runner (9 tests), CLI (8 tests), 8-task basic suite. 30/30 tests pass. llama-swap config for qwen2.5-7b-instruct. Deviation: used qwen2.5-7b (available GGUF) instead of qwen3.5-9b (not yet downloaded). Infra steps (llama-swap install, model download, Ollama removal) deferred to user. |
| Code Review | `/gauntlette-code-review` | 0 | — | — |
| QA | `/gauntlette-quality-check` | 0 | — | — |
| Human Review | `/gauntlette-human-review` | 0 | — | — |
| Ship It | `/gauntlette-ship-it` | 0 | — | — |

**VERDICT:** IMPLEMENTING — software harness complete (30/30 tests), infra setup pending

## Implementation Log

### What was built (2026-04-21)

Branch: `llm-bench-framework`

**Files created:**
- `.gitignore` — excludes .env*, results/, *.gguf, venv/
- `CLAUDE.md` — project instructions
- `config.yaml` — llama-swap config for qwen2.5-7b-instruct
- `pyproject.toml` — Python project (openai, anthropic, pyyaml, pytest)
- `bench/__init__.py`, `bench/__main__.py` — package + entry point
- `bench/scorer.py` — binary pass/fail scorer
- `bench/runner.py` — task execution engine (timeout, retry, rate limit, Anthropic/OpenAI/local)
- `bench/cli.py` — CLI with `run` subcommand, comparison table, JSONL output
- `bench/tasks/basic.yaml` — 8 tool-calling tasks
- `bench/tests/test_scorer.py` — 13 tests
- `bench/tests/test_runner.py` — 9 tests
- `bench/tests/test_cli.py` — 8 tests
- `docs/plans/main.md` — promoted plan

**Commits (6):**
1. Initialize repo with .gitignore, CLAUDE.md, plan
2. Add llama-swap config for qwen2.5-7b-instruct
3. Add Python project structure with pyproject.toml
4. Add binary pass/fail scorer with 13 tests
5. Add task runner with timeout, retry, rate limit handling
6. Add CLI entry point, basic task suite, CLI tests

**Deviations from plan:**
- Used qwen2.5-7b-instruct (available model) instead of qwen3.5-9b (not yet downloaded)
- Skipped README.md (plan listed it, but not yet needed)
- Infrastructure steps (1-4, 6) deferred: llama-swap not installed, Ollama still running, model download pending
- Used httpx directly instead of openai SDK for local/OpenAI requests (simpler, fewer layers); Anthropic SDK used for Claude models

**Test results:** 30/30 pass
