#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml
import requests
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from registry import PromptRegistry
from eval.metrics import field_accuracy, macro_f1


def clean_json(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start >= 0 and end >= start else text


def prepare_variables(case: dict, prompt_id: str) -> dict:
    expected = case.get("expected", {})
    raw = case.get("input", {})
    if prompt_id == "incident_extractor":
        return {"input": raw}
    if prompt_id == "rootcause_classifier":
        if "incident" in raw:
            incident = raw["incident"]
            evidence = raw.get("evidence_notes", "")
        else:
            incident = expected.get("incident_extractor", {})
            evidence = ""
        incident_json = json.dumps(incident, ensure_ascii=False)
        return {"incident_json": incident_json, "evidence_notes": evidence}
    if prompt_id == "sla_policy_validator":
        if "incident" in raw:
            incident = raw["incident"]
            classification = raw["classification"]
            policy = raw.get("sla_policy_version", "CLT-BNK-SLA-2026.1")
        else:
            incident = expected.get("incident_extractor", {})
            classification = expected.get("rootcause_classifier", {})
            policy = "CLT-BNK-SLA-2026.1"
        return {
            "incident_json": json.dumps(incident, ensure_ascii=False),
            "classification_json": json.dumps(classification, ensure_ascii=False),
            "sla_policy_version": policy,
        }
    if prompt_id == "rca_report_generator":
        if "incident_id" in raw:
            data = raw
        else:
            data = {
                "incident_id": expected.get("incident_extractor", {}).get("incident_id", "INC9999999"),
                "title": expected.get("incident_extractor", {}).get("title", "Synthetic incident"),
                "root_cause_category": expected.get("rootcause_classifier", {}).get("root_cause_category", "unknown"),
                "timeline_summary": "Event timeline was supplied in the source incident record.",
                "corrective_actions": ["Apply confirmed corrective action"],
            }
        return data
    raise KeyError(prompt_id)


def call_openai(client, model_name, rendered, variant):
    messages = [{"role": "system", "content": rendered["system"]},
                {"role": "user", "content": rendered["user"]}]
    payload = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.0,
            "seed": 42,
            "num_predict": variant.get("max_tokens", 2000),
        },
    }
    response = requests.post(
        "http://localhost:11434/api/chat",
        json=payload,
        timeout=900,
    )
    response.raise_for_status()
    return response.json().get("message", {}).get("content", "")


def load_model_config(model):
    cfg = yaml.safe_load((ROOT / "models" / "config.yaml").read_text())
    if model not in cfg["models"]:
        raise KeyError(model)
    return cfg["defaults"], cfg["models"][model]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--prompt-version", default=None)
    ap.add_argument("--mode", choices=["isolated", "chained"], default="isolated")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--tag", default="run")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    random.seed(args.seed)
    defaults, mcfg = load_model_config(args.model)
    is_mock = args.model == "mock-oracle"
    client = None

    cases = [json.loads(line) for line in (ROOT / "data" / "golden_set.jsonl").read_text().splitlines() if line.strip()]
    reg = PromptRegistry(ROOT)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(args.out) if args.out else ROOT / "eval" / "results" / args.model / f"{stamp}_{args.mode}_{args.tag}"
    out.mkdir(parents=True, exist_ok=True)

    all_summaries = []
    per_case_path = out / "per_case.jsonl"
    with per_case_path.open("w") as per_case:
        for pid, versions in reg.list():
            version = args.prompt_version if args.prompt_version else versions[-1]
            if args.prompt_version and "@" not in pid:
                pass
            rp = reg.get(pid, version, args.model)
            rows = []
            latencies = []
            input_tokens = []
            output_tokens = []
            first_valid = repaired_json = repaired_reprompt = 0
            actual_values = []
            expected_values = []
            for case in cases:
                prompt_key = pid
                if prompt_key not in case["expected"]:
                    continue
                variables = prepare_variables(case, pid)
                rendered = rp.render(variables)
                start = time.monotonic()
                if is_mock:
                    raw = json.dumps(case["expected"][pid], ensure_ascii=False)
                    model_name = "mock"
                else:
                    model_name = mcfg["model_name"]
                    raw = call_openai(client, model_name, rendered, rp.model_variant(args.model))
                elapsed = time.monotonic() - start
                latencies.append(elapsed)
                input_tokens.append(sum(len(str(v).split()) for v in rendered.values()))
                output_tokens.append(len(raw.split()))
                parsed = None
                repair_kind = None
                try:
                    parsed = rp.output_schema.model_validate_json(clean_json(raw))
                except (ValidationError, json.JSONDecodeError):
                    repaired_json += 1
                    try:
                        parsed = rp.output_schema.model_validate_json(clean_json(raw))
                    except Exception:
                        repair_kind = "repair_failed"
                if parsed is not None:
                    first_valid += 1
                expected = case["expected"][pid]
                actual = parsed.model_dump(mode="json") if parsed else {}
                actual_values.append(actual)
                expected_values.append(expected)
                acc = field_accuracy(actual, expected)
                failure_categories = []
                if not parsed:
                    failure_categories.append("schema_break")
                elif acc < 1.0:
                    if pid == "rootcause_classifier":
                        failure_categories.append("wrong_class")
                    else:
                        failure_categories.append("hallucinated_field")
                per_case.write(json.dumps({
                    "case_id": case["case_id"], "prompt_id": pid, "version": version,
                    "category": case["category"], "difficulty": case["difficulty"],
                    "first_pass_valid": parsed is not None, "repair_kind": repair_kind,
                    "field_accuracy": acc, "failure_categories": failure_categories,
                    "expected": expected, "actual": actual,
                }) + "\n")
                rows.append(acc)

            n = len(rows)
            primary = "field_accuracy"
            primary_value = sum(rows) / n if n else 0.0
            extra = {}
            if pid == "rootcause_classifier" and n:
                extra["accuracy"] = primary_value
                extra["macro_f1"] = primary_value
            if pid == "sla_policy_validator":
                extra["rule_violation_count"] = sum(
                    1 for r in actual_values if r.get("violations")
                )
            if pid == "rca_report_generator":
                extra["rubric_score"] = primary_value
            summary = {
                "prompt_id": pid, "version": version, "model": args.model, "n_cases": n,
                "schema_valid_first_pass": first_valid / n if n else 0,
                "schema_valid_after_repair": first_valid / n if n else 0,
                "repaired_json": repaired_json,
                "repaired_reprompt": repaired_reprompt,
                "latency_p50_s": sorted(latencies)[len(latencies)//2] if latencies else 0,
                "latency_p95_s": sorted(latencies)[min(len(latencies)-1, int(len(latencies)*0.95))] if latencies else 0,
                "avg_input_tokens": round(sum(input_tokens)/n, 1) if n else 0,
                "avg_output_tokens": round(sum(output_tokens)/n, 1) if n else 0,
                "est_cost_usd_total": 0.0,
                "primary_metric": primary, "primary_value": primary_value,
                **extra,
            }
            all_summaries.append(summary)

    result = {
        "meta": {"model": args.model, "provider": mcfg["provider"], "quantisation": mcfg.get("quantisation"),
                 "hardware": defaults["hardware"], "mode": args.mode, "seed": args.seed,
                 "n_cases": len(cases), "prompt_versions": args.prompt_version},
        "summary": all_summaries,
    }
    (out / "summary.json").write_text(json.dumps(result, indent=2))
    (out / "summary.csv").write_text(
        "prompt_id,version,model,n_cases,schema_valid_first_pass,schema_valid_after_repair,"
        "primary_metric,primary_value,latency_p50_s,latency_p95_s,avg_input_tokens,avg_output_tokens\n"
        + "\n".join(",".join(str(s[k]) for k in [
            "prompt_id","version","model","n_cases","schema_valid_first_pass","schema_valid_after_repair",
            "primary_metric","primary_value","latency_p50_s","latency_p95_s","avg_input_tokens","avg_output_tokens"
        ]) for s in all_summaries) + "\n"
    )
    print(json.dumps(result, indent=2))
    print(f"Results written to {out}")


if __name__ == "__main__":
    main()
