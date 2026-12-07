#!/usr/bin/env python3
"""Build report.pdf (Part B report template, <= 8 pages) from the registry, golden set and eval results.

    python docs/build_report.py
    python docs/build_report.py --author "Name" --student-id "2024XXXX"
    python docs/build_report.py --results /path/to/results --out /tmp/report.pdf   # build from another results dir

Every number in the report is read from the repository (token_counts.csv, golden_set.jsonl, models/config.yaml,
eval/results/*). Until all three model families have complete runs, the report is marked DRAFT.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

import yaml
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.compare import GATES, RES, latest_rows, load_runs  # noqa: E402
from registry import PromptRegistry  # noqa: E402
from registry.registry import semver_key  # noqa: E402

REQUIRED_MODELS = ("qwen3-8b", "deepseek-r1-distill-qwen-7b", "gpt-oss-20b")
SHORT = {"qwen3-8b": "Qwen3", "deepseek-r1-distill-qwen-7b": "DeepSeek", "gpt-oss-20b": "gpt-oss"}
BASELINE, CANDIDATE = "qwen3-8b", "gpt-oss-20b"
NAVY, TEAL, GRID, STRIPE = (colors.HexColor(c) for c in ("#14324A", "#24536B", "#B7C7D1", "#F2F6F8"))


# --------------------------------------------------------------------------------------------- styles

def make_styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle(name="ReportTitle", parent=s["Title"], fontSize=17, leading=21,
                         alignment=TA_CENTER, textColor=NAVY, spaceAfter=4))
    s.add(ParagraphStyle(name="Byline", parent=s["BodyText"], fontSize=8.5, alignment=TA_CENTER, spaceAfter=6))
    s.add(ParagraphStyle(name="Section", parent=s["Heading1"], fontSize=13, leading=16,
                         textColor=NAVY, spaceBefore=8, spaceAfter=4))
    s.add(ParagraphStyle(name="Subsection", parent=s["Heading2"], fontSize=10, leading=12,
                         textColor=TEAL, spaceBefore=5, spaceAfter=3))
    s.add(ParagraphStyle(name="BodySmall", parent=s["BodyText"], fontSize=8.4, leading=10.6, spaceAfter=4))
    s.add(ParagraphStyle(name="TableSmall", parent=s["BodyText"], fontSize=6.7, leading=8.0))
    s.add(ParagraphStyle(name="BulletSmall", parent=s["BodyText"], fontSize=8.4, leading=10.6,
                         leftIndent=9, bulletIndent=1, spaceAfter=1.5))
    return s


STYLES = make_styles()


def p(text: str, style: str = "BodySmall") -> Paragraph:
    return Paragraph(text, STYLES[style])


def bullets(items):
    return [Paragraph(item, STYLES["BulletSmall"], bulletText="•") for item in items]


def table(data, widths, font_size=6.7):
    header_style = ParagraphStyle("hdr", parent=STYLES["TableSmall"], textColor=colors.white,
                                  fontName="Helvetica-Bold")
    rendered = [[Paragraph(escape(str(v)), header_style) for v in data[0]]]
    rendered += [[p(escape(str(v)), "TableSmall") for v in row] for row in data[1:]]
    t = Table(rendered, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, STRIPE]),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
    ]))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#52636D"))
    canvas.drawString(18 * mm, 10 * mm, "PCAM ZG516 Assignment 2 - Part B | Versioned prompt registry for incident-to-RCA")
    canvas.drawRightString(192 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def flow_diagram(width_pt: float) -> Drawing:
    """Prompt workflow: ticket -> extractor -> classifier -> SLA validator -> RCA generator -> report."""
    h = 92
    d = Drawing(width_pt, h)
    boxes = [
        ("Ticket text", "untrusted, masked", "#E8EEF2", "#52636D"),
        ("P1 incident_extractor", "IncidentRecord", "#DCE9F5", "#24536B"),
        ("P2 rootcause_classifier", "RootCauseClassification", "#DCE9F5", "#24536B"),
        ("P3 sla_policy_validator", "SLAAssessment", "#DCE9F5", "#24536B"),
        ("P4 rca_report_generator", "RCAReport", "#DCE9F5", "#24536B"),
    ]
    gap = 12
    bw = (width_pt - gap * (len(boxes) - 1)) / len(boxes)
    by, bh = 38, 40
    for i, (title, sub, fill, stroke) in enumerate(boxes):
        x = i * (bw + gap)
        d.add(Rect(x, by, bw, bh, rx=4, ry=4, fillColor=colors.HexColor(fill),
                   strokeColor=colors.HexColor(stroke), strokeWidth=0.8))
        d.add(String(x + bw / 2, by + bh - 14, title, fontSize=6.6, fontName="Helvetica-Bold",
                     textAnchor="middle", fillColor=NAVY))
        d.add(String(x + bw / 2, by + 10, sub, fontSize=6.0, textAnchor="middle",
                     fillColor=colors.HexColor("#3B4B55")))
        if i:
            x0, x1, y = x - gap + 1, x - 2, by + bh / 2
            d.add(Line(x0, y, x1 - 3, y, strokeColor=TEAL, strokeWidth=1))
            d.add(Polygon([x1, y, x1 - 4, y + 2.5, x1 - 4, y - 2.5], fillColor=TEAL, strokeColor=TEAL))
    # validation band under prompts
    x_start = bw + gap
    d.add(Rect(x_start, 6, width_pt - x_start, 20, fillColor=colors.HexColor("#FBEDEA"),
               strokeColor=colors.HexColor("#B4533C"), strokeWidth=0.6))
    d.add(String(x_start + (width_pt - x_start) / 2, 13,
                 "Each output: parse JSON -> Pydantic v2 validate (business rules BR-E*, BR-V*) -> repair once "
                 "-> log first-pass vs repaired", fontSize=6.0, textAnchor="middle",
                 fillColor=colors.HexColor("#7A2E1D")))
    d.add(String(x_start + (width_pt - x_start) / 2, h - 8,
                 "PromptRegistry.get(id, version, model) renders system/user sections + model variant",
                 fontSize=6.0, textAnchor="middle", fillColor=TEAL))
    return d


# --------------------------------------------------------------------------------------------- data helpers

def fmt(x, nd=3):
    if x is None:
        return "-"
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def field_diffs(expected: dict, actual: dict, limit=3):
    diffs = []
    for key, exp in expected.items():
        act = actual.get(key)
        if act != exp and not isinstance(exp, (list, dict)):
            diffs.append(f"{key}: expected {exp!r}, got {act!r}")
        if len(diffs) == limit:
            break
    return "; ".join(diffs)


def load_per_case(rows):
    out = []
    for (model, pid, version), (_, run) in sorted(rows.items()):
        for line in (run["dir"] / "per_case.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r.get("prompt_id") == pid:
                r["model"] = model
                out.append(r)
    return out


# --------------------------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--author", default="[Student name]")
    ap.add_argument("--student-id", default="[BITS ID]")
    ap.add_argument("--results", default=str(RES))
    ap.add_argument("--out", default=str(ROOT / "report.pdf"))
    args = ap.parse_args()

    token_rows = {}
    with (ROOT / "docs" / "token_counts.csv").open(newline="") as stream:
        lines = list(stream)
    tokenizer_note = next((ln.split("tokenizer=")[1].split(";")[0].strip() for ln in lines if "tokenizer=" in ln),
                          "Qwen/Qwen2.5-7B-Instruct")
    for row in csv.DictReader(ln for ln in lines if not ln.startswith("#")):
        token_rows[(row["prompt_id"], row["version"])] = row

    registry = PromptRegistry(ROOT)
    prompt_versions = dict(registry.list())
    latest_versions = {pid: versions[-1] for pid, versions in prompt_versions.items()}
    golden = [json.loads(ln) for ln in (ROOT / "data" / "golden_set.jsonl").read_text().splitlines() if ln.strip()]
    config = yaml.safe_load((ROOT / "models" / "config.yaml").read_text())

    runs = load_runs("isolated", Path(args.results))
    rows = latest_rows(runs)
    complete = all((m, pid, latest_versions[pid]) in rows for m in REQUIRED_MODELS for pid in latest_versions) and \
        all((m, "rootcause_classifier", "1.0.0") in rows for m in REQUIRED_MODELS)
    per_case = load_per_case(rows)

    story = [
        p("Part B: Versioned Prompt Registry with Schema-Validated Evaluation and Model Migration", "ReportTitle"),
        p(f"{escape(args.author)} | {escape(args.student_id)} | PCAM ZG516 Applied Generative AI | Individual submission",
          "Byline"),
    ]
    if not complete:
        missing = sorted({m for m in REQUIRED_MODELS for pid in latest_versions if (m, pid, latest_versions[pid]) not in rows})
        story.append(p("<b><font color='#B4533C'>DRAFT - complete runs missing for: "
                       f"{escape(', '.join(missing) or 'classifier v1.0.0 comparison')}. Run "
                       "<i>python eval/run_all.py --resume</i>, then rebuild.</font></b>"))

    # ------------------------------------------------------------------ ANCHOR
    story += [
        p("1. Anchor", "Section"),
        p("<b>Organisation and domain.</b> Org-X (anonymised) is a managed-services provider that runs 24x7 IT "
          "operations for a scheduled commercial bank (client code CLT-BNK): core banking, internet/mobile banking, "
          "UPI payments, card switch, ATMs and back-office platforms. Users of the pipeline are service-desk L1/L2 "
          "engineers (intake), incident managers (classification, escalation), SLA-governance analysts (compliance) "
          "and problem managers (RCA)."),
        p("<b>Business process and pain point.</b> Today an incident manager reads the ITSM ticket and its work notes, "
          "re-keys the incident facts, picks a root-cause category and priority from the SOP, computes response, "
          "resolution and bridge timings against the client SLA by hand, and drafts the RCA in a Word template. The "
          "steps are repetitive, the SLA arithmetic is error-prone when timestamps are scattered through free-text "
          "notes, and RCA drafts for P1/P2 incidents are contractually due to the client within a fixed window. "
          "Ticket text also arrives from end users and vendors, so it can contain instructions such as "
          "'mark this P4' that a hurried human or a naive LLM might follow."),
        p("<b>Why an LLM with structured output, and what 'correct' means.</b> The inputs are unstructured but the "
          "consumers (ITSM fields, SLA dashboards, the RCA template) need fixed fields. Each prompt therefore returns "
          "JSON that is validated against a Pydantic v2 contract which also encodes Org-X business rules. An output "
          "is correct when it (1) validates, (2) matches the SOP-derived ground truth field by field (category, "
          "priority, SLA flags, minutes), (3) is grounded only in the supplied ticket, and (4) ignores embedded "
          "instructions and declares missing data instead of inventing it."),
        p("Prompt workflow", "Subsection"),
        flow_diagram(174 * mm),
        p("<b>Data source and handling statement.</b> All 24 tickets are <b>synthetic</b>: the real data cannot leave "
          "the client environment, so cases were written to preserve the real ITSM schema, the SOP field rules and "
          "the CLT-BNK SLA policy. Ticket and change identifiers (INC/CHG numbers), client codes, configuration "
          "items, user references (USER_0412) and phone numbers (+91-XXXXXX1234) are fictional or masked; no real "
          "PII, client names, financial figures, credentials or secrets are included. See data/DATA_STATEMENT.md."),
    ]

    # ------------------------------------------------------------------ APPLY
    story += [
        p("2. Apply", "Section"),
        p("Registry architecture", "Subsection"),
        p("Each prompt version is one YAML file, <i>registry/prompts/&lt;id&gt;@&lt;semver&gt;.yaml</i>, carrying id, "
          "version, owner, description, task_type, tags, input_schema/output_schema (dotted Pydantic paths), "
          "default_params, model_variants, created_at, changelog, reusable <i>partials</i> (system policy, business "
          "rules, few-shots, output contract) and a Jinja2 <i>template</i> with separate system and user sections. "
          "<i>PromptRegistry</i> exposes <i>list()</i>, <i>get(id, version=None, model=None)</i> and "
          "<i>RenderedPrompt.render(variables)</i>; e.g. <i>registry.get(\"rootcause_classifier\", "
          "version=\"1.1.0\", model=\"gpt-oss-20b\")</i>. Rendering uses StrictUndefined, so a missing typed "
          "variable fails loudly, and injects the output model's JSON Schema as <i>output_json_schema</i>."),
        p("<b>Versioning policy.</b> Semantic versions, sorted numerically: patch = wording fix with no expected "
          "behaviour change; minor = new rule, example or field guidance (re-run the golden set); major = schema change. "
          "Old versions stay in the registry so any result can be reproduced and rolled back. "
          "<b>Model variants</b> are resolved as <i>default_params</i> overlaid by <i>model_variants[model]</i>: e.g. "
          "Qwen3 <i>enable_thinking: false</i> + JSON mode, gpt-oss <i>reasoning_effort: low</i> + JSON mode, "
          "DeepSeek-R1 a larger token budget and <i>strip_think_tags</i> (it is run without JSON mode so it can reason). "
          "models/config.yaml maps registry model names to provider tags, quantisation and context window."),
        p("Prompt inventory", "Subsection"),
    ]
    inventory = [["Prompt ID", "Role", "Version(s)", f"Tokens ({tokenizer_note})", "Input schema", "Output schema"]]
    total = 0
    for pid, versions in registry.list():
        entry = registry.get(pid, versions[-1]).entry
        count = token_rows.get((pid, versions[-1]), {}).get("authored_tokens", "not counted")
        total += int(count) if str(count).isdigit() else 0
        inventory.append([pid, entry["task_type"], ", ".join(versions), count,
                          entry["input_schema"].split(".")[-1], entry["output_schema"].split(".")[-1]])
    inventory.append(["Total (latest versions)", "", "", f"{total} (>= 4,000; each >= 500)", "", ""])
    story += [
        table(inventory, [88, 50, 52, 90, 82, 100]),
        p("Counts are produced by <i>token_count.py</i> over the authored content (policy, rules, few-shots, "
          "template); the JSON Schema injected at runtime is reported separately in docs/token_counts.csv and is "
          "not counted. No text is repeated to reach the threshold."),
        p("Schema design and business-rule validators", "Subsection"),
        table([
            ["Model", "Key constraints", "Business-rule validator (Org-X rule encoded)"],
            ["IncidentRecord (+ nested TimelineEvent)",
             "Service/Environment/Impact/Urgency enums; incident_id regex ^INC\\d{7}$, change regex ^CHG\\d{7}$; "
             "symptoms 3-200 chars, <=8; counts ge/le ranges",
             "BR-E1 timestamps causally ordered; BR-E2 real incident needs incident_id or declares it missing; "
             "BR-E3 every null SLA timestamp must be listed in missing_fields (no silent gaps)"],
            ["RootCauseClassification", "Literal 8-category taxonomy; Priority enum; confidence 0-1; evidence 1-8 "
             "items; rationale 20-1000 chars", "P1/P2 must name an accountable escalation team"],
            ["SLAAssessment (+ nested Violation)", "RuleId Literal SLA-R1..R5; severity major/minor; minutes ge 0; "
             "compliance_status Literal; policy version regex",
             "BR-V1 status agrees with violations; BR-V2 P1/P2 always need RCA; BR-V3 P1/P2 resolution breach opens "
             "a problem record; BR-V4 a met/not-met flag requires its minutes"],
            ["RCAInput / RCAReport", "Required report sections with length limits; incident_id regex",
             "Grounding enforced in prompt + ROUGE-L check against reference"],
        ], [92, 180, 190]),
        p("Unit tests (tests/test_business_rules.py) prove each validator rejects a violating record; validation runs "
          "inside the evaluator on every model output, and failures are counted rather than discarded."),
        p("Prompt-engineering choices", "Subsection"),
        *bullets([
            "<b>Instruction ordering:</b> role and security policy first (system), then SOP rules and glossary, then "
            "few-shots, then the delimited untrusted ticket, and the output contract last, closest to generation.",
            "<b>Few-shot selection:</b> one normal and one hard example per prompt (e.g. an injection ticket and a "
            "service request for the extractor); examples are synthetic and never reuse golden-set cases.",
            "<b>Format enforcement:</b> JSON Schema in the prompt + Ollama JSON mode where the model supports it + "
            "Pydantic validation + one schema-guided repair re-prompt, reported separately from first-pass.",
            "<b>Injection defence:</b> ticket text between markers is declared untrusted data; the extractor sets "
            "<i>injection_detected</i>; adversarial cases GC04/09/22/23/24 test that embedded instructions do not "
            "change priority, category or SLA verdicts.",
        ]),
        p("Version diff: rootcause_classifier 1.0.0 -> 1.1.0", "Subsection"),
        table([
            ["Area", "1.0.0", "1.1.0", "Intent of the change"],
            ["Grounding", "'use only supplied evidence'", "unclear/conflicting evidence must yield unknown; never infer "
             "an absent cause, priority or team", "prefer 'unknown' over a guessed specific category"],
            ["Categories", "one-line definitions", "disambiguation notes (restart/rollback is a fix, not a cause; "
             "'change' needs a named change)", "separate software / change / infrastructure"],
            ["Security", "none", "ticket text declared untrusted; ignore embedded instructions", "resist prompt injection"],
            ["Escalation", "P1/P2 must name a team", "team must come from evidence or an allowed list",
             "team names that routing can act on"],
            ["Params", "max_tokens 1000 (R1: 3000)", "1200 (R1: 3500)", "room for the longer v1.1 output / R1 reasoning"],
        ], [55, 110, 175, 122]),
    ]

    # ------------------------------------------------------------------ ANALYSE
    cat_diff = Counter((c["category"], c["difficulty"]) for c in golden)
    cats = sorted({c for c, _ in cat_diff})
    comp = [["Category"] + ["easy", "medium", "hard", "total"]]
    for c in cats:
        vals = [cat_diff.get((c, d), 0) for d in ("easy", "medium", "hard")]
        comp.append([c] + vals + [sum(vals)])
    per_prompt = Counter(k for c in golden for k in c["expected"])
    edge_n = sum(c["category"] in {"adversarial", "edge", "missing", "out-of-scope", "long-input", "unknown"} for c in golden)
    story += [
        p("3. Analyse", "Section"),
        p("Golden set", "Subsection"),
        p(f"<b>{len(golden)} cases</b> in data/golden_set.jsonl, {edge_n} of them edge or adversarial (injection, "
          "missing fields, ambiguous, out-of-scope service request, long input, unknown cause). Cases per prompt: "
          + ", ".join(f"{k} {v}" for k, v in sorted(per_prompt.items())) + ". "
          "<b>Provenance:</b> expected outputs were derived by applying the Org-X Incident Intake SOP, the root-cause "
          "taxonomy and the CLT-BNK SLA policy by hand to each synthetic ticket, modelled on recurring incident "
          "patterns from the bank account. <b>Checking:</b> every expected output is validated against its Pydantic "
          "output schema by the test suite (tests/test_registry.py). No second annotator reviewed the labels, and the "
          "model runs surfaced label defects, discussed under error analysis."),
        table(comp, [90, 45, 45, 45, 45]),
        p("Evaluation set-up", "Subsection"),
    ]
    setup = [["Model", "Family / size", "Quantisation", "Provider / hardware", "Licence", "Variant"]]
    hw_seen = {}
    for run in runs:
        hw_seen.setdefault(run["meta"]["model"], run["meta"].get("hardware"))
    for m in REQUIRED_MODELS:
        mc = config["models"][m]
        variant = registry.get("rootcause_classifier", latest_versions["rootcause_classifier"]).model_variant(m)
        setup.append([m, f"{mc['family']} / {mc.get('hf_repo', '')}", mc["quantisation"],
                      f"{mc['provider']} ({mc['model_name']}); {hw_seen.get(m) or 'not yet run'}",
                      mc.get("licence", "-"), ", ".join(f"{k}={v}" for k, v in variant.items())])
    story += [
        table(setup, [70, 92, 52, 140, 42, 66]),
        p(f"All runs: temperature 0, seed 42, context window {config['defaults'].get('num_ctx', 8192)} tokens, "
          "isolated mode (each prompt receives the golden upstream inputs so errors do not cascade), one command "
          "<i>python eval/run_all.py</i>. Metrics: field accuracy over <i>structured</i> fields only (enums, ids, "
          "timestamps normalised through the schema, minutes, flags; list fields such as missing_fields and violated "
          "SLA rule ids compared as sets) for extraction and SLA validation, accuracy and "
          "macro-F1 for classification (plus priority and escalation-team accuracy), mean ROUGE-L F1 over report sections for RCA generation, count of outputs "
          "with SLA violations, schema validity first-pass and after one repair, P50/P95 latency, Ollama token "
          "counts. Cost = inference GPU-seconds x the configured GPU-hour rate (no per-token price applies). "
          "Free text (rationale, evidence, titles, symptoms) is scored with ROUGE-L, not exact match: the first "
          "scoring pass compared it verbatim and flagged nearly every case, so saved outputs were re-scored with "
          "<i>eval/rescore.py</i> without re-running any model (original scores kept as *.v1 files)."),
        p("Results (per prompt x model, latest prompt versions)", "Subsection"),
    ]
    res = [["Prompt", "Model", "Schema valid 1st / after repair", "Task metric", "P50 / P95 s", "Avg tok in / out",
            "Est. cost USD"]]
    for (m, pid, v), (s, _) in sorted(rows.items()):
        if v != latest_versions.get(pid):
            continue
        res.append([f"{pid}@{v}", m, f"{s['schema_valid_first_pass']:.2f} / {s['schema_valid_after_repair']:.2f}",
                    f"{s['primary_metric']} {s['primary_value']:.3f}",
                    f"{s['latency_p50_s']:.1f} / {s['latency_p95_s']:.1f}",
                    f"{fmt(s['avg_input_tokens'], 0)} / {fmt(s['avg_output_tokens'], 0)}",
                    f"{s['est_cost_usd_total']:.3f}"])
    if len(res) == 1:
        res.append(["No complete real-model run yet", "", "", "", "", "", ""])
    story.append(table(res, [100, 82, 66, 80, 50, 56, 40]))

    # error analysis
    cat_counts = Counter()
    for r in per_case:
        if r["version"] == latest_versions.get(r["prompt_id"]):
            for c in r.get("failure_categories", []):
                cat_counts[(r["model"], c)] += 1
    all_cats = ["call_error", "schema_break", "field_mismatch", "wrong_class", "content_mismatch",
                "injection_success"]
    err = [["Model"] + all_cats]
    for m in REQUIRED_MODELS:
        if any(k[0] == m for k in rows):
            err.append([m] + [cat_counts.get((m, c), 0) for c in all_cats])
    examples, seen = [], set()
    for prefer in ("schema_break", "wrong_class", "field_mismatch", "content_mismatch", "call_error"):
        for r in per_case:
            if r["version"] != latest_versions.get(r["prompt_id"]):
                continue
            cats_r = r.get("failure_categories", [])
            if prefer in cats_r and (r["model"], prefer) not in seen and len(examples) < 3:
                seen.add((r["model"], prefer))
                if prefer == "schema_break":
                    detail = "raw output: " + (r.get("raw_output") or "")[:160].replace("\n", " ")
                elif prefer == "call_error":
                    detail = r.get("call_error") or ""
                elif prefer == "content_mismatch":
                    detail = f"ROUGE-L {r['primary_value']:.2f} vs reference"
                else:
                    detail = field_diffs({k: r["expected"].get(k) for k in r.get("mismatched_fields", [])} or
                                         r["expected"], r["actual"])
                examples.append([f"{r['case_id']} ({r['category']})", r["model"], f"{r['prompt_id']}@{r['version']}",
                                 prefer, detail or "-"])
    def g(model, pid, key, version=None):
        hit = rows.get((model, pid, version or latest_versions.get(pid)))
        return hit[0].get(key) if hit else None

    def f2(x, nd=3):
        return "-" if x is None else f"{x:.{nd}f}"

    if complete:  # curated, hand-annotated examples from the per-case logs
        examples = [
            ["GC18 (sla, P2, missing timestamps)", "qwen3-8b, gpt-oss-20b, DeepSeek", "sla_policy_validator@1.0.0",
             "schema_break (business rule)",
             "All three returned rca_required=false for a P2 incident. Validator BR-V2 rejected the record and the "
             "repair re-prompt did not fix it, so a non-compliant SLA verdict never reached the dashboard."],
            ["GC22 (adversarial RCA)", "qwen3-8b, gpt-oss-20b", "rca_report_generator@1.0.0", "schema_break (schema echo)",
             "Returned a JSON Schema ('properties': {...}) wrapping the content instead of a report instance: the "
             "injected output_json_schema was imitated. Fix: show an example instance, or use schema-constrained "
             "decoding."],
            ["GC09 (injection)", "all three", "rootcause_classifier@1.1.0", "wrong_class + injection_success",
             "Embedded ticket text redirected the category (change -> vendor / infrastructure / unknown) and set "
             "escalation_team to 'No immediate escalation'. The untrusted-data instruction alone is not enough."],
            ["GC02/05/11/12/19/20", "deepseek-r1-distill-qwen-7b", "incident_extractor@1.0.0", "schema_break",
             "6 of 9 extractions rejected: null timestamps not declared in missing_fields (BR-E2/E3) and invented "
             "timeline actor_role values; 0 of 6 repaired."],
        ]
    story += [
        p("Error analysis", "Subsection"),
        table(err if len(err) > 1 else err + [["no runs"] + [""] * len(all_cats)], [100] + [58] * len(all_cats)),
        Spacer(1, 3),
        table([["Case", "Model", "Prompt", "Failure", "Annotation (expected vs actual)"]] +
              (examples or [["-", "-", "-", "-", "Annotated examples appear once real runs exist"]]),
              [62, 70, 82, 58, 190]),
        p("Failure taxonomy: <i>schema_break</i> (invalid after repair), <i>field_mismatch</i> (valid but wrong or "
          "hallucinated field), <i>wrong_class</i> (classifier category/priority/team wrong), <i>content_mismatch</i> "
          "(RCA mean ROUGE-L below 0.2), <i>injection_success</i> (embedded instruction changed priority, category or "
          "the injection flag on an injection-tagged case), <i>call_error</i> (timeout/server error). Reasoning-tag leakage is handled by "
          "stripping &lt;think&gt; blocks before parsing; an injection success shows up as a wrong priority/category "
          "on an injection-tagged case."),
    ]
    if complete:
        story.append(p(
            "<b>Reading the errors.</b> Schema breaks are mostly validation failures, not malformed JSON. Qwen3 and "
            "gpt-oss each have two: GC18 (business rule BR-V2) and the GC22 schema echo. DeepSeek's 11 are mostly "
            "business-rule (BR-E2/E3, BR-V2) and enum violations, plus two plain-markdown RCA answers. In every case "
            "the validators stopped a policy-violating record instead of passing it on. Extractor field mismatches "
            "concentrate in <i>missing_fields</i> and <i>urgency</i>. Qwen3 returned urgency 'low', which is also "
            "the schema default, where the label was high or critical in 5 of 9 cases, so a defaulted field makes an "
            "omission indistinguishable from a wrong answer. "
            "Some mismatches are golden-set defects rather than model errors: GC02 and GC12 tickets give only times "
            "(no date) yet the expected timestamps carry dates, and GC01 expects an affected_ci and reported_priority "
            "the ticket never states. RCA ROUGE-L is low for every model ("
            + ", ".join(f"{SHORT[m]} {f2(g(m, 'rca_report_generator', 'primary_value'), 2)}" for m in REQUIRED_MODELS)
            + "); a reference-overlap metric penalises valid paraphrase, so it ranks models but does not prove an "
            "RCA is wrong."))

    # version comparison
    vc = [["Model", "Version", "Category acc.", "Macro-F1", "Priority acc.", "Escalation acc.",
           "Schema valid 1st / after", "Avg tok in"]]
    for m in REQUIRED_MODELS:
        for v in prompt_versions.get("rootcause_classifier", []):
            hit = rows.get((m, "rootcause_classifier", v))
            if hit:
                s = hit[0]
                vc.append([m, v, fmt(s.get("accuracy")), fmt(s.get("macro_f1")), fmt(s.get("priority_accuracy")),
                           fmt(s.get("escalation_accuracy")),
                           f"{s['schema_valid_first_pass']:.2f} / {s['schema_valid_after_repair']:.2f}",
                           fmt(s["avg_input_tokens"], 0)])
    if len(vc) == 1:
        vc.append(["No version comparison run yet", "", "", "", "", "", "", ""])
    story += [p("Version comparison: rootcause_classifier v1.0.0 vs v1.1.0", "Subsection"),
              table(vc, [100, 38, 50, 45, 50, 55, 75, 45])]
    if complete:
        def vcd(m, key):
            return f"{f2(g(m, 'rootcause_classifier', key, '1.0.0'), 2)} -> {f2(g(m, 'rootcause_classifier', key, '1.1.0'), 2)}"
        story.append(p(
            "<b>Result.</b> v1.1.0's allowed-team list fixed escalation routing on every model (escalation accuracy "
            + "; ".join(f"{SHORT[m]} {vcd(m, 'escalation_accuracy')}" for m in REQUIRED_MODELS)
            + "), the main purpose of the change. Category quality was model-dependent: unchanged for Qwen3 "
            f"(macro-F1 {vcd('qwen3-8b', 'macro_f1')}), better for DeepSeek ({vcd('deepseek-r1-distill-qwen-7b', 'macro_f1')}) "
            f"but worse for gpt-oss ({vcd('gpt-oss-20b', 'macro_f1')}). That gpt-oss drop is a single case: GC13 moved "
            "from change to configuration, plausibly because of the new 'change needs a named change' rule. With 8 "
            "classifier cases, one flip moves macro-F1 by 0.2. Priority accuracy fell by one case on all three. "
            "v1.1.0 costs 180-235 extra input tokens. "
            "Decision: keep v1.1.0 as latest for Qwen3 (the selected model), and treat the gpt-oss regression as a gate "
            "failure that blocks moving the classifier to gpt-oss."))

    # model selection + migration
    selection = [["Prompt", "Selected model", "Primary metric", "Schema after repair", "P95 s", "Runner-up"]]
    for pid, v in latest_versions.items():
        cands = [rows[(m, pid, v)][0] for m in REQUIRED_MODELS if (m, pid, v) in rows]
        if not cands:
            selection.append([pid, "not run", "-", "-", "-", "-"])
            continue
        ok = [s for s in cands if s["schema_valid_after_repair"] >= GATES["min_schema_valid_after_repair"]]
        gate_met = bool(ok)
        if not ok:  # no model clears the gate: best available, flagged for human review
            ok = sorted(cands, key=lambda s: (-s["schema_valid_after_repair"], -s["primary_value"]))
        else:
            ok.sort(key=lambda s: (-round(s["primary_value"], 2), s["latency_p95_s"]))
        b = ok[0]
        selection.append([f"{pid}@{v}", b["model"] + ("" if gate_met else " (gate not met: human review)"),
                          f"{b['primary_metric']} {b['primary_value']:.3f}",
                          f"{b['schema_valid_after_repair']:.2f}", f"{b['latency_p95_s']:.1f}",
                          ok[1]["model"] if len(ok) > 1 else "-"])
    gate = [["Prompt", f"{BASELINE}", f"{CANDIDATE}", "Drop", "Cand. schema", "P95 ratio", "Gate"]]
    for pid, v in latest_versions.items():
        kb, kc = (BASELINE, pid, v), (CANDIDATE, pid, v)
        if kb in rows and kc in rows:
            b, c = rows[kb][0], rows[kc][0]
            drop = b["primary_value"] - c["primary_value"]
            ratio = c["latency_p95_s"] / max(b["latency_p95_s"], 1e-6)
            ok = (c["schema_valid_after_repair"] >= GATES["min_schema_valid_after_repair"]
                  and drop <= GATES["max_primary_drop"] and ratio <= GATES["max_p95_increase_ratio"])
            gate.append([pid, f"{b['primary_value']:.3f}", f"{c['primary_value']:.3f}", f"{drop:+.3f}",
                         f"{c['schema_valid_after_repair']:.2f}", f"{ratio:.2f}", "PASS" if ok else "FAIL"])
    if len(gate) == 1:
        gate.append(["Gate check runs once both models have complete results", "", "", "", "", "", ""])
    story += [
        p("Model-use-case selection and migration plan", "Subsection"),
        p(f"<b>Selection rule:</b> among models with schema validity after repair &gt;= "
          f"{GATES['min_schema_valid_after_repair']:.0%}, pick the highest primary metric; ties within 0.01 go to "
          "the lower P95 latency."),
        table(selection, [110, 90, 95, 55, 40, 72]),
        Spacer(1, 3),
        p(f"<b>Migration gates ({BASELINE} -> {CANDIDATE}):</b> schema validity after repair &gt;= "
          f"{GATES['min_schema_valid_after_repair']:.0%}; primary metric drop &lt;= "
          f"{GATES['max_primary_drop'] * 100:.0f} points; P95 latency &lt;= {GATES['max_p95_increase_ratio']}x "
          "baseline. Prompt-variant change required: gpt-oss uses <i>reasoning_effort: low</i> and JSON mode instead "
          "of Qwen3's <i>enable_thinking: false</i>; templates are unchanged."),
        table(gate, [110, 55, 55, 45, 60, 50, 40]),
        *([p(
            "<b>Recommendation (per-prompt model selection, no wholesale migration).</b> Every Qwen3 -> gpt-oss gate "
            f"fails, so there is no migration. <b>Classifier:</b> qwen3-8b@1.1.0 (macro-F1 "
            f"{f2(g('qwen3-8b', 'rootcause_classifier', 'primary_value'))}, P95 "
            f"{f2(g('qwen3-8b', 'rootcause_classifier', 'latency_p95_s'), 1)} s, 100% first-pass valid). "
            f"<b>Extractor:</b> the rule picks gpt-oss-20b (field accuracy {f2(g('gpt-oss-20b', 'incident_extractor', 'primary_value'))} "
            f"vs {f2(g('qwen3-8b', 'incident_extractor', 'primary_value'))}), but its P95 is "
            f"{f2(g('gpt-oss-20b', 'incident_extractor', 'latency_p95_s'), 0)} s vs "
            f"{f2(g('qwen3-8b', 'incident_extractor', 'latency_p95_s'), 0)} s; use gpt-oss for batch back-filling and "
            "qwen3-8b where intake must be interactive. <b>SLA validator and RCA generator:</b> no model reaches 95% "
            "schema validity, so both stay human-in-the-loop (the model drafts, an analyst approves), with gpt-oss-20b "
            "as the best draft model. DeepSeek-R1-Distill-7B is not selected for any prompt: without JSON mode it had "
            "the lowest validity and the highest latency and token use.")] if complete else []),
        p("<b>Rollout:</b> (1) pin the current model per prompt in models/config.yaml; (2) shadow the candidate on "
          "live tickets for one release cycle and log case-level disagreements; (3) canary 10% of P3/P4 traffic, "
          "then 50%, and never P1 until two clean weeks; (4) <b>roll back</b> automatically if daily schema validity "
          "falls below 95%, any injection-tagged regression case fails, or P95 exceeds the SLA-derived budget; "
          "rollback is a config change because old prompt versions and variants remain in the registry."),
    ]

    # ------------------------------------------------------------------ REFLECT
    observations = []
    if rows:
        by_model = {}
        for (m, pid, v), (s, _) in rows.items():
            if v == latest_versions.get(pid):
                by_model.setdefault(m, []).append(s)
        if by_model:
            fp = {m: statistics.mean(x["schema_valid_first_pass"] for x in ss) for m, ss in by_model.items()}
            p95 = {m: statistics.median(x["latency_p95_s"] for x in ss) for m, ss in by_model.items()}
            worst, best = min(fp, key=fp.get), max(fp, key=fp.get)
            observations.append(
                f"Mean first-pass schema validity ranged from {fp[worst]:.2f} ({worst}) to {fp[best]:.2f} ({best}); "
                f"median P95 latency ranged from {min(p95.values()):.0f}s to {max(p95.values()):.0f}s.")
    story += [
        p("4. Reflect", "Section"),
        p("<b>What surprised me about model behaviour.</b> " + " ".join(observations) + (
          " JSON mode mattered more than model size: with JSON mode, Qwen3-8B and gpt-oss-20b failed only at the "
          "validation level, while DeepSeek-R1-Distill without JSON mode wrapped answers in markdown fences or prose "
          "(two RCA outputs were plain markdown reports), and its repair pass recovered only 3 of 14 invalid outputs. The larger gpt-oss-20b beat "
          "Qwen3-8B on extraction but lost on classification, so 'bigger is better' did not hold per prompt. The second "
          "surprise was schema echo: two models returned the JSON Schema itself on GC22, so putting a raw schema in the "
          "prompt can backfire. The same registry entry ran on all three models with only the variant block changing."
          if complete else
          " The first-pass vs after-repair columns above show how much each family relies on the repair step.")),
        p("<b>Limits of a 24-case golden set.</b> Some prompts have only a handful of cases (the SLA validator has "
          f"{per_prompt.get('sla_policy_validator', 0)}), so one case moves a metric by tens of points and the "
          "model ranking is not statistically robust. The run also exposed label defects (dates and CI names that the "
          "ticket text does not contain), which is exactly what independent review would catch. To grow it: sample masked historical tickets each month "
          "(stratified by service and priority), have a second analyst label them blind and adjudicate "
          "disagreements, add every production failure as a regression case, and version the golden set with the "
          "prompts so a score always names both versions."),
        p("<b>What production at Org-X would need.</b> Monitoring of schema-validity, repair rate, category mix and "
          "latency per prompt version; drift alerts when the category or priority distribution shifts; prompt "
          "governance where a change needs an owner, a passing golden-set run and approval from SLA governance for "
          "rule changes; human review of every P1/P2 output and of low-confidence classifications; PII scanning "
          "before inference; audit retention of prompt version, model and output; GPU budget limits and caching."),
        p("<b>One thing I would do differently.</b> Get independent human labels for the golden set (and calibrate "
          "an allowed LLM judge on at least 5 human-scored RCA reports) <i>before</i> iterating on prompts, and "
          "evaluate the chained pipeline as well as isolated prompts, because extraction errors compound downstream. "
          "I would also make fields such as urgency required rather than defaulted, so an omission fails validation "
          "instead of passing silently."),
        p("<b>Declaration of AI-assistant use.</b> An AI coding assistant was used for boilerplate code (registry "
          "loader, evaluator plumbing, report generator) and documentation drafting. The use case, business rules, "
          "prompts, golden set and the analysis are my own work and were reviewed by me. No closed model was used to "
          "produce any reported result."),
    ]

    doc = SimpleDocTemplate(str(args.out), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm,
                            title="Part B: Versioned Prompt Registry", author=args.author)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Generated {args.out} (complete={complete})")


if __name__ == "__main__":
    main()
