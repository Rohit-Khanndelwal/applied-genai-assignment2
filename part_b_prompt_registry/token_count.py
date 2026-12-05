"""Proves the registry meets the >=4,000-token / >=500-per-prompt constraint.

Counts the authored prompt content (system policy, business rules, few-shots, template) of the
LATEST version of every prompt with the tokenizer of a target model. The runtime JSON schema
that is injected at render time is reported separately and not counted towards the total.

Usage:
    python token_count.py                                  # Qwen2.5 tokenizer from Hugging Face
    python token_count.py --tokenizer Qwen/Qwen3-8B
    python token_count.py --tokenizer openai/gpt-oss-20b
    python token_count.py --tiktoken-file path/qwen.tiktoken   # offline fallback (same BPE vocab)
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from registry import PromptRegistry  # noqa: E402

QWEN_PAT = (r"""(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}| ?[^\s\p{L}\p{N}]+[\r\n]*|"""
            r"""\s*[\r\n]+|\s+(?!\S)|\s+""")


def load_counter(args):
    if args.tiktoken_file:
        import tiktoken
        ranks = {}
        for line in Path(args.tiktoken_file).read_bytes().splitlines():
            if line:
                tok, rank = line.split()
                ranks[base64.b64decode(tok)] = int(rank)
        enc = tiktoken.Encoding("qwen-offline", pat_str=QWEN_PAT, mergeable_ranks=ranks, special_tokens={})
        return (lambda s: len(enc.encode(s, disallowed_special=()))), f"Qwen BPE vocab (offline tiktoken: {Path(args.tiktoken_file).name})"
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.tokenizer)
    return (lambda s: len(tok.encode(s, add_special_tokens=False))), args.tokenizer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokenizer", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--tiktoken-file", default=None)
    ap.add_argument("--all-versions", action="store_true")
    ap.add_argument("--out", default="docs/token_counts.csv")
    args = ap.parse_args()
    count, tok_name = load_counter(args)
    reg = PromptRegistry()
    rows, total = [], 0
    for pid, versions in reg.list():
        for v in (versions if args.all_versions else [versions[-1]]):
            rp = reg.get(pid, v)
            n = count(reg.static_text(pid, v))
            schema_n = count(rp.output_json_schema)
            rows.append({"prompt_id": pid, "version": v, "role": rp.entry["task_type"],
                         "authored_tokens": n, "runtime_schema_tokens": schema_n,
                         "input_schema": rp.entry["input_schema"], "output_schema": rp.entry["output_schema"],
                         "ok_ge_500": n >= 500})
            if v == versions[-1]:
                total += n
    print(f"Tokenizer: {tok_name}\n")
    print(f"{'prompt_id':24s} {'ver':7s} {'role':15s} {'authored':>9s} {'+schema':>8s}  >=500")
    for r in rows:
        print(f"{r['prompt_id']:24s} {r['version']:7s} {r['role']:15s} {r['authored_tokens']:9d} "
              f"{r['runtime_schema_tokens']:8d}  {'yes' if r['ok_ge_500'] else 'NO'}")
    print(f"\nTOTAL authored tokens (latest versions): {total}  ->  {'PASS' if total >= 4000 else 'FAIL'} (>= 4,000)")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
        f.write(f"# tokenizer={tok_name}; total_latest={total}\n")
    ok = total >= 4000 and all(r["ok_ge_500"] for r in rows)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
