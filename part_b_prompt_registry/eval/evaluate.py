#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import platform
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
from eval.scoring import canonical_expected, score_case, summarise_task


def clean_json(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start >= 0 and end >= start else text


def prepare_variables(case: dict, prompt_id: str, prompt) -> tuple[object, dict]:
    expected = case.get("expected", {})
    raw = case.get("input", {})
    if prompt_id == "incident_extractor":
        validated = prompt.input_schema.model_validate(raw)
        return validated, {"input": validated.model_dump(mode="json")}
    if prompt_id == "rootcause_classifier":
        if isinstance(raw.get("incident"), dict):
            payload = {
                "incident": raw["incident"],
                "evidence_notes": raw.get("evidence_notes", ""),
            }
        else:
            incident = expected.get("incident_extractor", {})
            ticket = raw.get("ticket_text", "")
            if not incident:
                match = re.search(r"\bINC\d{7}\b", ticket)
                incident_id = match.group(0) if match else None
                missing = ["detected_at", "responded_at", "resolved_at"]
                if incident_id is None:
                    missing.append("incident_id")
                incident = {
                    "is_incident": True,
                    "incident_id": incident_id,
                    "title": f"Incident evidence for {incident_id or 'unidentified ticket'}",
                    "service": "other",
                    "environment": "prod",
                    "impact": "single_user",
                    "urgency": "low",
                    "detected_at": None,
                    "responded_at": None,
                    "bridge_opened_at": None,
                    "resolved_at": None,
                    "symptoms": [],
                    "timeline": [],
                    "customer_updates_count": 0,
                    "repeat_count_30d": 0,
                    "missing_fields": missing,
                }
            payload = {
                "incident": incident,
                "evidence_notes": raw.get("evidence_notes", ticket),
            }
        validated = prompt.input_schema.model_validate(payload)
        return validated, {
            "incident_json": validated.incident.model_dump_json(),
            "evidence_notes": validated.evidence_notes,
        }
    if prompt_id == "sla_policy_validator":
        if "incident" in raw:
            payload = {
                "incident": raw["incident"],
                "classification": raw["classification"],
                "sla_policy_version": raw.get("sla_policy_version", "CLT-BNK-SLA-2026.1"),
            }
        else:
            payload = {
                "incident": expected.get("incident_extractor", {}),
                "classification": expected.get("rootcause_classifier", {}),
                "sla_policy_version": "CLT-BNK-SLA-2026.1",
            }
        validated = prompt.input_schema.model_validate(payload)
        return validated, {
            "incident_json": validated.incident.model_dump_json(),
            "classification_json": validated.classification.model_dump_json(),
            "sla_policy_version": validated.sla_policy_version,
        }
    if prompt_id == "rca_report_generator":
        if "incident_id" in raw:
            data = raw
        else:
            title = raw.get("ticket_text", "Synthetic incident").splitlines()[0][:145]
            if len(title) < 5:
                title = "Synthetic incident"
            data = {
                "incident_id": expected.get("incident_extractor", {}).get("incident_id", "INC9999999"),
                "title": expected.get("incident_extractor", {}).get("title", title),
                "root_cause_category": expected.get("rootcause_classifier", {}).get("root_cause_category", "unknown"),
                "timeline_summary": raw.get("ticket_text", "Event timeline was supplied in the source incident record."),
                "corrective_actions": ["Apply only actions supported by the incident evidence"],
            }
        validated = prompt.input_schema.model_validate(data)
        return validated, validated.model_dump(mode="json")
    raise KeyError(prompt_id)


def call_model(defaults, model_name, messages, variant):
    headers = {"Content-Type": "application/json"}
    if defaults.get("api_key"):
        headers["Authorization"] = f"Bearer {defaults['api_key']}"
    if defaults.get("provider") == "ollama":
        payload = {
            "model": model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": variant.get("temperature", 0.0),
                "seed": variant.get("seed", 42),
                "num_predict": variant.get("max_tokens", 2000),
                # Ollama defaults to a 4096-token context and silently truncates longer
                # prompts; rendered prompts here reach ~3,800 tokens before output.
                "num_ctx": int(defaults.get("num_ctx", 8192)),
            },
        }
        if variant.get("response_format") == "json_object":
            payload["format"] = "json"
        if "enable_thinking" in variant:
            payload["think"] = variant["enable_thinking"]
        elif variant.get("reasoning_effort"):
            payload["think"] = variant["reasoning_effort"]
        base_url = defaults["base_url"].rstrip("/").removesuffix("/v1")
        endpoint = f"{base_url}/api/chat"
    else:
        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": variant.get("temperature", 0.0),
            "seed": variant.get("seed", 42),
            "max_tokens": variant.get("max_tokens", 2000),
        }
        if variant.get("response_format") == "json_object":
            payload["response_format"] = {"type": "json_object"}
        endpoint = f"{defaults['base_url'].rstrip('/')}/chat/completions"
    response = requests.post(endpoint, json=payload, headers=headers, timeout=defaults["timeout_s"])
    response.raise_for_status()
    body = response.json()
    if defaults.get("provider") == "ollama":
        content = body["message"]["content"]
        prompt_tokens = body.get("prompt_eval_count")
        completion_tokens = body.get("eval_count")
    else:
        content = body["choices"][0]["message"]["content"]
        usage = body.get("usage", {})
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")
    if not isinstance(content, str):
        raise ValueError("Model returned no text content")
    return content, prompt_tokens, completion_tokens


def repair_with_model(
    defaults: dict,
    model_name: str,
    output_schema: str,
    invalid_output: str,
    timeout: int,
):
    request_defaults = {**defaults, "timeout_s": timeout}
    return call_model(
        request_defaults,
        model_name,
        [
            {
                "role": "system",
                "content": "Repair the supplied response into exactly one JSON object that "
                "matches the given schema. Preserve its facts; do not invent missing information. "
                "Return JSON only.",
            },
            {
                "role": "user",
                "content": f"JSON Schema:\n{output_schema}\n\nInvalid response:\n{invalid_output}",
            },
        ],
        {"temperature": 0, "max_tokens": 2000, "response_format": "json_object"},
    )


def load_model_config(model):
    cfg = yaml.safe_load((ROOT / "models" / "config.yaml").read_text())
    if model not in cfg["models"]:
        raise KeyError(model)
    return cfg["defaults"], cfg["models"][model]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--prompt-id", default=None)
    ap.add_argument("--prompt-version", default=None)
    ap.add_argument(
        "--mode",
        choices=["isolated"],
        default="isolated",
        help="evaluate each prompt independently; chained execution is not implemented",
    )
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--tag", default="run")
    ap.add_argument("--out", default=None)
    ap.add_argument(
        "--hardware",
        default=None,
        help="hardware description to record; defaults to the detected platform",
    )
    args = ap.parse_args()
    if args.prompt_version and not args.prompt_id:
        ap.error("--prompt-version requires --prompt-id")
    random.seed(args.seed)
    defaults, mcfg = load_model_config(args.model)
    request_defaults = {**defaults, "provider": mcfg["provider"]}
    is_mock = args.model == "mock-oracle"
    cases = [json.loads(line) for line in (ROOT / "data" / "golden_set.jsonl").read_text().splitlines() if line.strip()]
    reg = PromptRegistry(ROOT)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(args.out) if args.out else ROOT / "eval" / "results" / args.model / f"{stamp}_{args.mode}_{args.tag}"
    out.mkdir(parents=True, exist_ok=True)

    selected_prompts = reg.list()
    if args.prompt_id:
        selected_prompts = [entry for entry in selected_prompts if entry[0] == args.prompt_id]
        if not selected_prompts:
            ap.error(f"unknown prompt id: {args.prompt_id}")

    all_summaries = []
    per_case_path = out / "per_case.jsonl"
    with per_case_path.open("w") as per_case:
        for pid, versions in selected_prompts:
            version = args.prompt_version if args.prompt_version else versions[-1]
            rp = reg.get(pid, version, args.model)
            rows = []
            latencies = []
            input_tokens = []
            output_tokens = []
            first_valid = repair_attempts = repair_successes = 0
            scored_rows = []
            for case in cases:
                prompt_key = pid
                if prompt_key not in case["expected"]:
                    continue
                _, variables = prepare_variables(case, pid, rp)
                rendered = rp.render(variables)
                start = time.monotonic()
                call_error = None
                if is_mock:
                    raw = json.dumps(case["expected"][pid], ensure_ascii=False)
                    prompt_tokens = sum(len(str(v).split()) for v in rendered.values())
                    completion_tokens = len(raw.split())
                else:
                    model_name = mcfg["model_name"]
                    variant = {**rp.entry.get("default_params", {}), **rp.model_variant(args.model)}
                    try:
                        raw, prompt_tokens, completion_tokens = call_model(
                            request_defaults,
                            model_name,
                            [{"role": "system", "content": rendered["system"]},
                             {"role": "user", "content": rendered["user"]}],
                            variant,
                        )
                    except (requests.RequestException, ValueError, KeyError) as exc:
                        # A timeout or server error is a measured failure for this case,
                        # not a reason to lose the rest of the run.
                        call_error = f"{type(exc).__name__}: {exc}"[:300]
                        raw, prompt_tokens, completion_tokens = "", None, None
                first_pass_latency = time.monotonic() - start
                prompt_tokens_total = prompt_tokens
                completion_tokens_total = completion_tokens
                parsed = None
                repair_kind = None
                if call_error is not None:
                    repair_kind = "call_error"
                try:
                    parsed = rp.output_schema.model_validate_json(clean_json(raw))
                except (ValidationError, json.JSONDecodeError):
                    if call_error is not None:
                        pass
                    elif not is_mock:
                        repair_attempts += 1
                        try:
                            repaired, repair_input, repair_output = repair_with_model(
                                request_defaults,
                                mcfg["model_name"],
                                rp.output_json_schema,
                                raw,
                                defaults["timeout_s"],
                            )
                        except (requests.RequestException, ValueError, KeyError) as exc:
                            call_error = f"repair {type(exc).__name__}: {exc}"[:300]
                            repaired, repair_input, repair_output = "", None, None
                        if prompt_tokens_total is not None and repair_input is not None:
                            prompt_tokens_total += repair_input
                        else:
                            prompt_tokens_total = None
                        if completion_tokens_total is not None and repair_output is not None:
                            completion_tokens_total += repair_output
                        else:
                            completion_tokens_total = None
                        try:
                            parsed = rp.output_schema.model_validate_json(clean_json(repaired))
                            repair_successes += 1
                            repair_kind = "model_reprompt"
                        except (ValidationError, json.JSONDecodeError):
                            repair_kind = "repair_failed"
                    else:
                        repair_kind = "mock_output_invalid"
                elapsed = time.monotonic() - start
                latencies.append(elapsed)
                if prompt_tokens_total is not None:
                    input_tokens.append(prompt_tokens_total)
                if completion_tokens_total is not None:
                    output_tokens.append(completion_tokens_total)
                if parsed is not None:
                    if repair_kind is None:
                        first_valid += 1
                expected = canonical_expected(case["expected"][pid], rp.output_schema)
                actual = parsed.model_dump(mode="json") if parsed else {}
                sc = score_case(pid, expected, actual, parsed is not None,
                                tags=case.get("tags", []), call_error=call_error)
                case_metric = sc["primary_value"]
                scored_rows.append({**sc, "expected": expected, "actual": actual})
                per_case.write(json.dumps({
                    "case_id": case["case_id"], "prompt_id": pid, "version": version,
                    "category": case["category"], "difficulty": case["difficulty"],
                    "input_valid": True,
                    "first_pass_valid": repair_kind is None and parsed is not None,
                    "after_repair_valid": parsed is not None,
                    "repair_kind": repair_kind,
                    "call_error": call_error,
                    "raw_output": raw if not parsed else None,
                    "latency_s": elapsed,
                    "first_pass_latency_s": first_pass_latency,
                    "input_tokens": prompt_tokens_total,
                    "output_tokens": completion_tokens_total,
                    **sc, "tags": case.get("tags", []),
                    "expected": expected, "actual": actual,
                }) + "\n")
                per_case.flush()
                print(f"[{args.model}] {pid}@{version} {case['case_id']}: "
                      f"valid={parsed is not None} metric={case_metric:.3f} "
                      f"t={elapsed:.0f}s err={call_error}", flush=True)
                rows.append(case_metric)

            n = len(rows)
            if n == 0:
                raise ValueError(f"No golden cases contain expected output for prompt {pid}")
            primary, primary_value, extra = summarise_task(pid, scored_rows)
            summary = {
                "prompt_id": pid, "version": version, "model": args.model, "n_cases": n,
                "schema_valid_first_pass": first_valid / n if n else 0,
                "schema_valid_after_repair": (first_valid + repair_successes) / n,
                "repair_attempts": repair_attempts,
                "repair_successes": repair_successes,
                "latency_p50_s": sorted(latencies)[len(latencies)//2] if latencies else 0,
                "latency_p95_s": sorted(latencies)[min(len(latencies)-1, int(len(latencies)*0.95))] if latencies else 0,
                "avg_input_tokens": round(sum(input_tokens)/len(input_tokens), 1) if input_tokens else None,
                "avg_output_tokens": round(sum(output_tokens)/len(output_tokens), 1) if output_tokens else None,
                # Self-hosted inference has no per-token price; estimate GPU-time cost as
                # wall-clock inference time x the configured GPU-hour rate (models/config.yaml).
                "est_cost_usd_total": 0.0 if is_mock else round(
                    sum(latencies) / 3600 * float(mcfg.get("cost_per_gpu_hour_usd", 0.0)), 4),
                "cost_basis": "mock; no inference cost" if is_mock else (
                    f"GPU-time estimate: inference seconds x ${mcfg.get('cost_per_gpu_hour_usd', 0.0)}/GPU-hour"),
                "primary_metric": primary, "primary_value": primary_value,
                **extra,
            }
            summary["token_count_source"] = (
                "mock word estimate" if is_mock else "Ollama prompt_eval_count/eval_count"
            )
            all_summaries.append(summary)

    result = {
        "meta": {"model": args.model, "provider": mcfg["provider"], "quantisation": mcfg.get("quantisation"),
                 "hardware": args.hardware or f"{platform.platform()}; accelerator unspecified",
                 "mode": args.mode, "seed": args.seed,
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
