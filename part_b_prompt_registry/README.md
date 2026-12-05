# Part B: Versioned Prompt Registry

Synthetic incident-to-RCA pipeline for PCAM ZG516 Assignment 2.

## Structure

- `registry/prompts/*.yaml`: four versioned prompt artifacts
- `registry/registry.py`: load, list, get, render and model-variant API
- `schemas/*.py`: Pydantic v2 input and output contracts
- `data/golden_set.jsonl`: 22 checked, masked cases
- `eval/evaluate.py`: reproducible evaluator
- `eval/compare.py`: cross-model/report tables
- `models/config.yaml`: open-weight endpoint and hardware metadata
- `token_count.py`: prompt-token verification
- `report.pdf`: report deliverable

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama serve
ollama pull qwen3:latest
ollama pull deepseek-r1:7b
ollama pull gpt-oss:20b
```

## One-command reproducible evaluation

```bash
python eval/evaluate.py --model qwen3-8b --tag cross-model
python eval/evaluate.py --model deepseek-r1-distill-qwen-7b --tag cross-model
python eval/evaluate.py --model gpt-oss-20b --tag cross-model
python eval/evaluate.py --model mock-oracle --tag local-smoke
python eval/compare.py --baseline qwen3-8b --candidate gpt-oss-20b
```

Fixed seed: 42. The isolated mode evaluates every prompt against the cases that provide
its expected output. The mock oracle is a harness self-test and must not be reported as a
real-model result.

## Verify registry and schemas

```bash
python registry/registry.py
python token_count.py --tokenizer Qwen/Qwen2.5-7B-Instruct
python eval/evaluate.py --model mock-oracle --tag local-smoke
pytest -q
```

## AI-assistant declaration

Code scaffolding and initial documentation were produced with an AI coding assistant.
The use case, business rules, golden cases and final engineering decisions were reviewed
and approved by the student.
