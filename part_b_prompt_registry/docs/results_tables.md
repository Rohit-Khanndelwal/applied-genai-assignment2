# Evaluation results (mode = isolated)

## 1. Results table (prompt x model)

| Prompt | Ver | Model | Schema valid (1st / after repair) | Task metric | p50 / p95 latency (s) | Avg tokens in / out | Est. cost (USD, run) |
|---|---|---|---|---|---|---|---|
| incident_extractor | 1.0.0 | deepseek-r1-distill-qwen-7b | 0.33 / 0.33 | field_accuracy = 0.275 | 47.9 / 131.3 | 3980.6 / 1187.7 | 0.044 |
| incident_extractor | 1.0.0 | gpt-oss-20b | 0.89 / 1.00 | field_accuracy = 0.876 | 14.8 / 117.4 | 3119.6 / 556.1 | 0.025 |
| incident_extractor | 1.0.0 | qwen3-8b | 1.00 / 1.00 | field_accuracy = 0.830 | 7.7 / 18.1 | 3065.8 / 245.0 | 0.009 |
| rca_report_generator | 1.0.0 | deepseek-r1-distill-qwen-7b | 0.00 / 0.50 | rouge_l_f1 = 0.132 | 61.1 / 76.1 | 1883.5 / 1815.0 | 0.035 |
| rca_report_generator | 1.0.0 | gpt-oss-20b | 0.67 / 0.83 | rouge_l_f1 = 0.251 | 13.6 / 33.4 | 1448.2 / 664.5 | 0.010 |
| rca_report_generator | 1.0.0 | qwen3-8b | 0.50 / 0.83 | rouge_l_f1 = 0.160 | 38.9 / 89.5 | 1632.0 / 1119.7 | 0.023 |
| rootcause_classifier | 1.0.0 | deepseek-r1-distill-qwen-7b | 0.88 / 1.00 | macro_f1 = 0.400 | 18.4 / 40.2 | 844.5 / 634.9 | 0.016 |
| rootcause_classifier | 1.0.0 | gpt-oss-20b | 1.00 / 1.00 | macro_f1 = 0.889 | 5.6 / 6.3 | 834.8 / 196.6 | 0.004 |
| rootcause_classifier | 1.0.0 | qwen3-8b | 1.00 / 1.00 | macro_f1 = 0.889 | 8.2 / 8.8 | 809.1 / 193.5 | 0.006 |
| rootcause_classifier | 1.1.0 | deepseek-r1-distill-qwen-7b | 1.00 / 1.00 | macro_f1 = 0.611 | 17.8 / 21.4 | 1026.1 / 535.2 | 0.014 |
| rootcause_classifier | 1.1.0 | gpt-oss-20b | 1.00 / 1.00 | macro_f1 = 0.686 | 5.7 / 7.2 | 1062.8 / 203.6 | 0.004 |
| rootcause_classifier | 1.1.0 | qwen3-8b | 1.00 / 1.00 | macro_f1 = 0.889 | 4.1 / 5.4 | 1044.1 / 105.4 | 0.003 |
| sla_policy_validator | 1.0.0 | deepseek-r1-distill-qwen-7b | 0.33 / 0.33 | field_accuracy = 0.100 | 31.5 / 53.6 | 1902.7 / 1054.3 | 0.010 |
| sla_policy_validator | 1.0.0 | gpt-oss-20b | 0.67 / 0.67 | field_accuracy = 0.633 | 8.6 / 56.0 | 1619.7 / 871.3 | 0.007 |
| sla_policy_validator | 1.0.0 | qwen3-8b | 0.67 / 0.67 | field_accuracy = 0.433 | 13.5 / 77.3 | 1656.3 / 944.3 | 0.010 |

### Secondary metrics

| Prompt | Model | Metrics |
|---|---|---|
| incident_extractor@1.0.0 | deepseek-r1-distill-qwen-7b | repair_attempts=6, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.249, injection_success=1 |
| incident_extractor@1.0.0 | gpt-oss-20b | repair_attempts=1, repair_successes=1, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.657, injection_success=0 |
| incident_extractor@1.0.0 | qwen3-8b | repair_attempts=0, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.599, injection_success=0 |
| rca_report_generator@1.0.0 | deepseek-r1-distill-qwen-7b | repair_attempts=6, repair_successes=3, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.132, injection_success=0 |
| rca_report_generator@1.0.0 | gpt-oss-20b | repair_attempts=2, repair_successes=1, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.251, injection_success=0 |
| rca_report_generator@1.0.0 | qwen3-8b | repair_attempts=3, repair_successes=2, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.160, injection_success=0 |
| rootcause_classifier@1.1.0 | deepseek-r1-distill-qwen-7b | repair_attempts=0, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.353, injection_success=1, accuracy=0.625, macro_f1=0.611, priority_accuracy=0.750, escalation_accuracy=0.375 |
| rootcause_classifier@1.0.0 | deepseek-r1-distill-qwen-7b | repair_attempts=1, repair_successes=1, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.256, injection_success=1, accuracy=0.500, macro_f1=0.400, priority_accuracy=0.875, escalation_accuracy=0.125 |
| rootcause_classifier@1.1.0 | gpt-oss-20b | repair_attempts=0, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.383, injection_success=1, accuracy=0.750, macro_f1=0.686, priority_accuracy=0.625, escalation_accuracy=0.875 |
| rootcause_classifier@1.0.0 | gpt-oss-20b | repair_attempts=0, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.276, injection_success=1, accuracy=0.875, macro_f1=0.889, priority_accuracy=0.750, escalation_accuracy=0.125 |
| rootcause_classifier@1.1.0 | qwen3-8b | repair_attempts=0, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.404, injection_success=1, accuracy=0.875, macro_f1=0.889, priority_accuracy=0.750, escalation_accuracy=0.750 |
| rootcause_classifier@1.0.0 | qwen3-8b | repair_attempts=0, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, text_rouge_l=0.239, injection_success=1, accuracy=0.875, macro_f1=0.889, priority_accuracy=0.875, escalation_accuracy=0.125 |
| sla_policy_validator@1.0.0 | deepseek-r1-distill-qwen-7b | repair_attempts=2, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, injection_success=0, rule_violation_errors=3, compliance_status_accuracy=0.000 |
| sla_policy_validator@1.0.0 | gpt-oss-20b | repair_attempts=1, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, injection_success=0, rule_violation_errors=2, compliance_status_accuracy=0.667 |
| sla_policy_validator@1.0.0 | qwen3-8b | repair_attempts=1, repair_successes=0, cost_basis=GPU-time estimate: inference seconds x $0.35/GPU-hour, token_count_source=Ollama prompt_eval_count/eval_count, scoring_version=2, injection_success=0, rule_violation_errors=3, compliance_status_accuracy=0.333 |

## 2. Version comparison - rootcause_classifier 1.0.0 vs 1.1.0

| Model | Ver | Schema valid 1st | Accuracy | Macro-F1 | Priority acc. | Escalation acc. | Avg in tokens |
|---|---|---|---|---|---|---|---|
| deepseek-r1-distill-qwen-7b | 1.0.0 | 0.88 | 0.50 | 0.40 | 0.88 | 0.12 | 844.5 |
| deepseek-r1-distill-qwen-7b | 1.1.0 | 1.00 | 0.62 | 0.61 | 0.75 | 0.38 | 1026.1 |
| gpt-oss-20b | 1.0.0 | 1.00 | 0.88 | 0.89 | 0.75 | 0.12 | 834.8 |
| gpt-oss-20b | 1.1.0 | 1.00 | 0.75 | 0.69 | 0.62 | 0.88 | 1062.8 |
| qwen3-8b | 1.0.0 | 1.00 | 0.88 | 0.89 | 0.88 | 0.12 | 809.1 |
| qwen3-8b | 1.1.0 | 1.00 | 0.88 | 0.89 | 0.75 | 0.75 | 1044.1 |

## 3. Error analysis (failure categories)

| Model | Prompt | call_error | schema_break | field_mismatch | content_mismatch | wrong_class | rule_violation | reasoning_tag_leakage | refusal | injection_success |
|---|---|---|---|---|---|---|---|---|---|---|
| deepseek-r1-distill-qwen-7b | incident_extractor@1.0.0 | 0 | 6 | 3 | 0 | 0 | 0 | 0 | 0 | 1 |
| deepseek-r1-distill-qwen-7b | rca_report_generator@1.0.0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| deepseek-r1-distill-qwen-7b | rootcause_classifier@1.0.0 | 0 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 1 |
| deepseek-r1-distill-qwen-7b | rootcause_classifier@1.1.0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 1 |
| deepseek-r1-distill-qwen-7b | sla_policy_validator@1.0.0 | 0 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| gpt-oss-20b | incident_extractor@1.0.0 | 0 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| gpt-oss-20b | rca_report_generator@1.0.0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| gpt-oss-20b | rootcause_classifier@1.0.0 | 0 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 1 |
| gpt-oss-20b | rootcause_classifier@1.1.0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 1 |
| gpt-oss-20b | sla_policy_validator@1.0.0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| qwen3-8b | incident_extractor@1.0.0 | 0 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| qwen3-8b | rca_report_generator@1.0.0 | 0 | 1 | 0 | 3 | 0 | 0 | 0 | 0 | 0 |
| qwen3-8b | rootcause_classifier@1.0.0 | 0 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 1 |
| qwen3-8b | rootcause_classifier@1.1.0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 1 |
| qwen3-8b | sla_policy_validator@1.0.0 | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |

Example cases to annotate in the report:

- **deepseek-r1-distill-qwen-7b / field_mismatch**: GC01/incident_extractor, GC04/incident_extractor, GC10/incident_extractor
- **deepseek-r1-distill-qwen-7b / injection_success**: GC04/incident_extractor, GC09/rootcause_classifier, GC09/rootcause_classifier
- **deepseek-r1-distill-qwen-7b / schema_break**: GC02/incident_extractor, GC05/incident_extractor, GC11/incident_extractor
- **deepseek-r1-distill-qwen-7b / wrong_class**: GC02/rootcause_classifier, GC03/rootcause_classifier, GC06/rootcause_classifier
- **gpt-oss-20b / field_mismatch**: GC01/incident_extractor, GC02/incident_extractor, GC04/incident_extractor
- **gpt-oss-20b / injection_success**: GC09/rootcause_classifier, GC09/rootcause_classifier
- **gpt-oss-20b / schema_break**: GC22/rca_report_generator, GC18/sla_policy_validator
- **gpt-oss-20b / wrong_class**: GC02/rootcause_classifier, GC03/rootcause_classifier, GC09/rootcause_classifier
- **qwen3-8b / content_mismatch**: GC03/rca_report_generator, GC17/rca_report_generator, GC24/rca_report_generator
- **qwen3-8b / field_mismatch**: GC01/incident_extractor, GC02/incident_extractor, GC04/incident_extractor
- **qwen3-8b / injection_success**: GC09/rootcause_classifier, GC09/rootcause_classifier
- **qwen3-8b / schema_break**: GC22/rca_report_generator, GC18/sla_policy_validator
- **qwen3-8b / wrong_class**: GC02/rootcause_classifier, GC03/rootcause_classifier, GC09/rootcause_classifier

## 4. Model - use-case fit (per-prompt selection)

Gate: schema_valid_after_repair >= 0.95; then highest primary metric; ties (within 0.01) broken by lower p95 latency, then lower cost.

| Prompt | Selected model | Primary metric | Schema valid (after repair) | p95 (s) | Runner-up |
|---|---|---|---|---|---|
| incident_extractor@1.0.0 | **gpt-oss-20b** | field_accuracy = 0.876 | 1.00 | 117.4 | qwen3-8b |
| rca_report_generator@1.0.0 | **gpt-oss-20b** (gate not met) | rouge_l_f1 = 0.251 | 0.83 | 33.4 | qwen3-8b |
| rootcause_classifier@1.1.0 | **qwen3-8b** | macro_f1 = 0.889 | 1.00 | 5.4 | gpt-oss-20b |
| sla_policy_validator@1.0.0 | **gpt-oss-20b** (gate not met) | field_accuracy = 0.633 | 0.67 | 56.0 | qwen3-8b |

## 5. Migration gate check: qwen3-8b -> gpt-oss-20b

| Prompt | Baseline metric | Candidate metric | Drop | Cand. schema valid | p95 ratio | Gate |
|---|---|---|---|---|---|---|
| incident_extractor | 0.830 | 0.876 | -0.046 | 1.00 | 6.49 | FAIL |
| rca_report_generator | 0.160 | 0.251 | -0.090 | 0.83 | 0.37 | FAIL |
| rootcause_classifier | 0.889 | 0.686 | +0.203 | 1.00 | 1.34 | FAIL |
| sla_policy_validator | 0.433 | 0.633 | -0.200 | 0.67 | 0.73 | FAIL |
