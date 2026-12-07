#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.compare import latest_rows, load_runs
from registry import PromptRegistry

OUT = ROOT / "report.pdf"
REQUIRED_MODELS = ("qwen3-8b", "deepseek-r1-distill-qwen-7b", "gpt-oss-20b")


def main() -> None:
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle", parent=styles["Title"], fontSize=20, leading=24,
        alignment=TA_CENTER, textColor=colors.HexColor("#14324A"), spaceAfter=12,
    ))
    styles.add(ParagraphStyle(
        name="Section", parent=styles["Heading1"], fontSize=14, leading=17,
        textColor=colors.HexColor("#14324A"), spaceBefore=4, spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="Subsection", parent=styles["Heading2"], fontSize=10.5, leading=13,
        textColor=colors.HexColor("#24536B"), spaceBefore=6, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="BodySmall", parent=styles["BodyText"], fontSize=8.5, leading=11,
        spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="TableSmall", parent=styles["BodyText"], fontSize=6.8, leading=8.2,
    ))

    def p(text: str, style: str = "BodySmall") -> Paragraph:
        return Paragraph(text, styles[style])

    def table(data, widths, font_size=7.0):
        rendered = [
            [p(escape(str(value)), "TableSmall") for value in row]
            for row in data
        ]
        result = Table(rendered, colWidths=widths, repeatRows=1, hAlign="LEFT")
        result.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24536B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B7C7D1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6F8")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return result

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#52636D"))
        canvas.drawString(18 * mm, 12 * mm, "Part B | Synthetic IT incident prompt registry")
        canvas.drawRightString(192 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    token_rows = {}
    with (ROOT / "docs" / "token_counts.csv").open(newline="") as stream:
        for row in csv.DictReader(line for line in stream if not line.startswith("#")):
            token_rows[(row["prompt_id"], row["version"])] = row

    registry = PromptRegistry(ROOT)
    prompt_versions = dict(registry.list())
    golden = [
        json.loads(line)
        for line in (ROOT / "data" / "golden_set.jsonl").read_text().splitlines()
        if line.strip()
    ]
    categories = Counter(case["category"] for case in golden)
    adversarial = sum(case["category"] == "adversarial" for case in golden)
    injections = sum("injection" in case.get("tags", []) for case in golden)

    runs = load_runs("isolated")
    rows = latest_rows(runs)
    latest_versions = {pid: versions[-1] for pid, versions in prompt_versions.items()}
    completed_models = {model for model, _, _ in rows}
    complete = all(model in completed_models for model in REQUIRED_MODELS)
    if complete:
        complete = all(
            (model, prompt_id, latest_versions[prompt_id]) in rows
            for model in REQUIRED_MODELS
            for prompt_id in latest_versions
        ) and all(
            (model, "rootcause_classifier", "1.0.0") in rows
            for model in REQUIRED_MODELS
        )

    story = [
        p("Part B: Versioned Prompt Registry with Schema-Validated Evaluation and Model Migration", "ReportTitle"),
        p(
            "<b>Submission status: "
            + ("Cross-model runs complete; student review still required." if complete
               else "DRAFT — complete three-model evaluation is not yet available.")
            + "</b>",
        ),
        p("Anchor", "Section"),
        p("<b>Organisation and domain.</b> Org-X is a fictional managed banking IT support operation. "
          "Incident managers, L1/L2/L3 engineers, SLA governance and problem-management teams are the intended users."),
        p("<b>Process and pain point.</b> Staff currently extract incident facts, assign root-cause categories, "
          "check response/resolution obligations and draft RCAs from ITSM tickets. The study does not claim measured "
          "time savings; it tests whether structured generation can reduce repetitive field work while preserving evidence."),
        p("<b>Correctness.</b> Outputs must satisfy Pydantic contracts, remain grounded in supplied incident facts, "
          "follow severity/SLA rules and avoid treating instructions embedded in ticket text as policy."),
        table([
            ["Workflow step", "Prompt", "Output consumed by next step"],
            ["1", "Incident extractor", "Structured IncidentRecord"],
            ["2", "Root-cause classifier", "Category, confidence, priority and escalation team"],
            ["3", "SLA policy validator", "SLA flags, violations and required follow-up"],
            ["4", "RCA report generator", "Evidence-based incident report"],
        ], [30, 150, 320]),
        Spacer(1, 6),
        p("<b>Data handling.</b> All tickets are synthetic and masked. IDs, client codes and configuration items are "
          "fictional; no real PII, financial figures, credentials or confidential records are included."),
        PageBreak(),
        p("Apply", "Section"),
        p("Registry architecture and prompt inventory", "Subsection"),
        p("YAML files store prompt metadata, versions, templates, few-shot examples and model variants. "
          "The Python registry exposes list/get/render operations. The latest authored-token counts below use "
          "the Qwen2.5-7B-Instruct tokenizer; runtime schema tokens are excluded from the 4,000-token threshold."),
    ]

    inventory = [["Prompt ID", "Role", "Version", "Tokens", "Input schema", "Output schema"]]
    latest_token_total = 0
    for prompt_id, versions in registry.list():
        version = versions[-1]
        entry = registry.get(prompt_id, version).entry
        count = token_rows.get((prompt_id, version), {}).get("authored_tokens", "not counted")
        if count != "not counted":
            latest_token_total += int(count)
        inventory.append([
            prompt_id, entry["task_type"], version, count,
            entry["input_schema"].split(".")[-1], entry["output_schema"].split(".")[-1],
        ])
    inventory.append(["Total latest-version authored tokens", "", "", str(latest_token_total), "", ""])
    story.extend([
        table(inventory, [100, 65, 50, 45, 115, 115]),
        Spacer(1, 6),
        p("Schema design and business rules", "Subsection"),
        p("The Pydantic v2 models use Literals/enums, nested timeline and violation models, regex/length/range "
          "constraints and custom validators. BR-E1 orders timestamps; BR-E2/E3 require missing fields to be declared; "
          "BR-V1 aligns SLA status with violations; BR-V2/V3 require RCA/problem records for applicable P1/P2 breaches; "
          "BR-V4 prevents SLA flags without elapsed-time values. Tests assert representative invalid records are rejected."),
        p("Prompt engineering and versioning", "Subsection"),
        p("Prompts separate system policy, task rules, few-shots and JSON output contracts. They explicitly treat ticket "
          "content as untrusted evidence. Classifier v1.1.0 adds evidence-grounding, category-disambiguation and P1/P2 "
          "escalation rules while retaining v1.0.0 for regression comparison."),
        PageBreak(),
        p("Analyse", "Section"),
        p("Golden set and evaluation method", "Subsection"),
        p(f"The set contains {len(golden)} synthetic cases. {adversarial} are tagged in the adversarial category and "
          f"{injections} carry an injection tag. Cases are checked against the relevant Pydantic input and output schemas "
          "by automated tests. No independent domain-expert adjudication is recorded; student/domain review remains necessary."),
        table(
            [["Category", "Count"]] + [[category, count] for category, count in sorted(categories.items())],
            [200, 70],
        ),
        Spacer(1, 6),
        p("The evaluator uses seed 42, parses and validates each model response, separately counts first-pass and "
          "repair success, records per-case JSONL and reports task metrics: field accuracy for extraction/validation, "
          "accuracy and macro-F1 for classification, and ROUGE-L F1 for RCA generation. It records latency and Ollama "
          "token counts. Local inference cost is reported as zero API spend; hardware/electricity cost is excluded."),
        p("Configured model families and execution provenance", "Subsection"),
    ])

    config = yaml.safe_load((ROOT / "models" / "config.yaml").read_text())
    model_data = [["Model", "Family", "Provider", "Quantisation", "Observed hardware"]]
    for model in REQUIRED_MODELS:
        model_config = config["models"][model]
        metadata = next((run["meta"] for run in runs if run["meta"]["model"] == model), {})
        model_data.append([
            model, model_config["family"], model_config["provider"],
            metadata.get("quantisation", model_config.get("quantisation", "unknown")),
            metadata.get("hardware", "no complete run captured"),
        ])
    story.extend([
        table(model_data, [110, 75, 55, 85, 140]),
        PageBreak(),
        p("Results", "Section"),
        p("Only complete real-model runs against the current 24-case set are included. Mock-oracle outputs are "
          "harness checks and are never presented as model quality."),
    ])

    result_table = [[
        "Prompt", "Model", "Schema valid 1st/after", "Task metric", "P50/P95 s", "Avg tokens in/out", "API cost USD",
    ]]
    for (model, prompt_id, version), (summary, run) in sorted(rows.items()):
        if version != latest_versions.get(prompt_id):
            continue
        result_table.append([
            f"{prompt_id}@{version}", model,
            f"{summary['schema_valid_first_pass']:.2f}/{summary['schema_valid_after_repair']:.2f}",
            f"{summary['primary_metric']}={summary['primary_value']:.3f}",
            f"{summary['latency_p50_s']:.2f}/{summary['latency_p95_s']:.2f}",
            f"{summary['avg_input_tokens']}/{summary['avg_output_tokens']}",
            f"{summary['est_cost_usd_total']:.3f}",
        ])
    if len(result_table) == 1:
        result_table.append(["No complete real-model result available", "", "", "", "", "", ""])
    story.extend([
        table(result_table, [95, 70, 75, 65, 50, 80, 55], font_size=6.5),
        Spacer(1, 5),
    ])
    if not complete:
        story.append(p(
            "<b>Blocking result gap.</b> The assignment requires the complete golden set on Qwen, DeepSeek and "
            "gpt-oss-20b. The required complete runs and version comparisons are not yet all present in this repository. "
            "Do not interpret the table as a completed cross-model study.",
        ))
    else:
        story.append(p(
            "All three model families have complete current-set runs and both classifier versions. "
            "Use the per-case JSONL logs for the annotated failure review.",
        ))
    story.extend([
        PageBreak(),
        p("Version comparison and failure analysis", "Section"),
        p("Classifier version comparison", "Subsection"),
    ])

    version_table = [["Model", "Version", "Macro-F1", "Accuracy", "Schema valid 1st/after"]]
    for model in REQUIRED_MODELS:
        for version in ("1.0.0", "1.1.0"):
            result = rows.get((model, "rootcause_classifier", version))
            if result:
                summary, _ = result
                version_table.append([
                    model, version,
                    f"{summary.get('macro_f1', 0):.3f}",
                    f"{summary.get('accuracy', 0):.3f}",
                    f"{summary['schema_valid_first_pass']:.2f}/{summary['schema_valid_after_repair']:.2f}",
                ])
    if len(version_table) == 1:
        version_table.append(["No complete version comparison available", "", "", "", ""])
    story.extend([
        table(version_table, [125, 55, 65, 65, 130]),
        Spacer(1, 8),
        p("Failure examples", "Subsection"),
    ])
    failure_examples = []
    for (model, prompt_id, version), (_, run) in sorted(rows.items()):
        per_case_path = run["dir"] / "per_case.jsonl"
        for line in per_case_path.read_text().splitlines():
            case_result = json.loads(line)
            categories_found = case_result.get("failure_categories", [])
            if case_result.get("prompt_id") == prompt_id and categories_found:
                failure_examples.append([
                    model, case_result["case_id"], f"{prompt_id}@{version}",
                    ", ".join(categories_found),
                ])
                if len(failure_examples) == 3:
                    break
        if len(failure_examples) == 3:
            break
    failure_table = [["Model", "Case", "Prompt/version", "Failure category"]] + failure_examples
    if not failure_examples:
        failure_table.append([
            "No complete failure examples available", "", "",
            "Review expected/actual fields in per-case JSONL",
        ])
    story.extend([
        table(failure_table, [110, 50, 140, 140]),
        Spacer(1, 8),
        p("Failure categories are schema break, field mismatch, content mismatch and wrong class. "
          "The examples identify cases for human review; JSONL stores expected and actual output for each case."),
        PageBreak(),
        p("Model selection and migration", "Section"),
    ])

    selection = [["Prompt", "Selected model", "Primary metric", "Schema after repair", "P95 s"]]
    for prompt_id, version in latest_versions.items():
        candidates = [
            rows[(model, prompt_id, version)][0]
            for model in REQUIRED_MODELS
            if (model, prompt_id, version) in rows
            and rows[(model, prompt_id, version)][0]["schema_valid_after_repair"] >= 0.95
        ]
        if not candidates:
            selection.append([prompt_id, "not selected", "incomplete evidence", "-", "-"])
        else:
            candidates.sort(key=lambda item: (-item["primary_value"], item["latency_p95_s"]))
            best = candidates[0]
            selection.append([
                prompt_id, best["model"],
                f"{best['primary_metric']}={best['primary_value']:.3f}",
                f"{best['schema_valid_after_repair']:.2f}",
                f"{best['latency_p95_s']:.2f}",
            ])
    story.extend([
        p("Per-prompt use-case fit (quality gate: schema-valid-after-repair &gt;= 95%)", "Subsection"),
        table(selection, [115, 105, 100, 95, 50]),
        Spacer(1, 8),
        p("Migration gates", "Subsection"),
        p("Use Qwen3 as the baseline and gpt-oss-20b as a candidate. Switch only if schema validity after repair is "
          "at least 95%, the primary metric drops by no more than 2 percentage points, and P95 latency is no more than "
          "1.5x baseline. Keep the current mapping pinned, shadow the candidate for one release cycle, compare "
          "case-level disagreements and roll back immediately if a gate fails. No recommendation is made until all "
          "required runs have completed."),
        p("Reflection", "Section"),
        p("The schema-first design and explicit evidence rules make failures observable instead of silently accepting "
          "malformed output. The current synthetic set is small and may not represent real incident variation; additional "
          "historical, masked, adjudicated cases and prompt-injection variants are required. Independent domain review "
          "and production-like latency/cost measurements remain open."),
        p("Production readiness", "Subsection"),
        p("Production would require approved prompt ownership/versioning, human review for uncertain classifications, "
          "PII controls, audit retention, SLA-rule governance, rate and context limits, model/license review, drift "
          "monitoring, shadow deployment, cost budgets and a tested rollback runbook. One change for the next iteration "
          "is to obtain independent human labels before tuning prompts."),
        p("<b>AI-assistant declaration.</b> AI assistance was used for implementation and report drafting. "
          "The student must review the business rules, expected answers, model findings and final recommendations "
          "before submission."),
    ])

    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=20 * mm,
        title="Part B: Versioned Prompt Registry",
        author="PCAM ZG516 assignment submission",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Generated {OUT}")


if __name__ == "__main__":
    main()
