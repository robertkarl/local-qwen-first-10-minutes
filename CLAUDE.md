# Local LLM Tool-Calling Benchmark Framework

## Project Structure

- `bench/` — Python benchmark harness package
  - `cli.py` — CLI entry point (`python -m bench`)
  - `runner.py` — Task execution engine (sends prompts to models)
  - `scorer.py` — Binary pass/fail scoring
  - `tasks/` — Task suite definitions (YAML)
  - `tests/` — pytest tests
- `config.yaml` — llama-swap configuration
- `results/` — Timestamped benchmark results (gitignored)

## Running

```bash
# Activate venv
source venv/bin/activate

# Run benchmarks
python -m bench run --suite basic --models qwen2.5-7b-instruct
python -m bench run --suite basic --models qwen2.5-7b-instruct,claude-sonnet-4-6

# Run tests
python -m pytest bench/tests/
```

## API Keys

Set via environment variables only. No `.env` files.
- `ANTHROPIC_API_KEY` — for Claude models
- `OPENAI_API_KEY` — for GPT models

## Conventions

- Binary scoring: tool name + args must match exactly
- Results stored as JSONL in `results/{timestamp}_{suite}_{model}.jsonl`
- Local models go through llama-swap on `http://localhost:8080/v1`
- Cloud models route by prefix: `claude-*` → Anthropic, `gpt-*` → OpenAI
