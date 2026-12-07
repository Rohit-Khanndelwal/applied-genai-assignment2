# Part B: Versioned Prompt Registry

Synthetic incident-to-RCA pipeline for PCAM ZG516 Assignment 2.

## Structure

- `registry/prompts/*.yaml`: four versioned prompt artifacts
- `registry/registry.py`: load, list, get, render and model-variant API
- `schemas/*.py`: Pydantic v2 input and output contracts
- `data/golden_set.jsonl`: 24 masked cases, including 4 adversarial-category cases and 5 injection-tagged cases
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
python eval/run_all.py --hardware "Intel Core i9-9880H, 16 GiB RAM; Ollama CPU-only"
```

This runs all prompts on the three configured models, evaluates classifier v1.0.0
for the version comparison, then writes cross-model and migration-gate tables.
Add `--resume` to skip model/run pairs that already finished (for example after a Colab
disconnect), or `--models qwen3-8b` to run a subset. A request that times out is logged as
a `call_error` case rather than aborting the run. Ollama is called with `num_ctx: 8192`
(set in `models/config.yaml`), because its 4096-token default would silently truncate the
~3,800-token rendered prompts.

Recommended: run the full study on a GPU with `notebooks/PartB_Colab.ipynb` (about 1-2 h on
a T4). On a CPU-only laptop one call takes several minutes, so the full run takes 10+ hours.
For individual runs:

```bash
python eval/evaluate.py --model qwen3-8b --tag cross-model
python eval/evaluate.py --model mock-oracle --tag local-smoke
python eval/compare.py --baseline qwen3-8b --candidate gpt-oss-20b
python docs/build_report.py --author "Your Name" --student-id "BITS ID"
```

### Google Colab Ollama setup

The Colab notebook installs `zstd` before running Ollama's installer. If the
installer reports that `zstd` is missing, rerun the model setup cell after running:

```bash
!apt-get -qq update && apt-get -qq install -y zstd
```

Then rerun the notebook's Ollama installation/startup cell. The `FileNotFoundError`
for `ollama serve` is a consequence of the installer failing before it installed
the `ollama` executable; do not run the evaluation cells until Ollama is available.

`docs/build_report.py` writes `report.pdf` and marks it as a draft until the required
current-golden-set model runs and classifier-version comparisons are present.

Fixed seed: 42. Isolated evaluation runs each prompt only on cases with its expected
output. Chained evaluation is not implemented and is intentionally not offered by the CLI.
The mock oracle is a harness self-test and must not be reported as a real-model result.
Real-run metadata records the actual host platform and states that the accelerator is
unspecified unless `--hardware` is supplied. Include the CPU/GPU and memory in that
argument before using the results in the report, for example:

```bash
python eval/evaluate.py --model qwen3-8b --hardware "Colab T4 16 GB; Ollama Q4_K_M"
```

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
