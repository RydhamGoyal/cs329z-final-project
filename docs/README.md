# Documentation

This folder holds the write-ups, audited tables and frozen inputs behind the [paper](../final_report/main.pdf). The [main README](../README.md) gives the install steps and the commands that regenerate each table. Paths below are relative to this folder. Links into `outputs/` point to the raw runs, which are not in git; `hf download RydhamGoyal/verifying-tool-outcomes-runs --repo-type dataset --local-dir outputs` fetches them from the [Hugging Face dataset](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs).

The retail experiments ran in stages, and the file names follow them: the *native matrix* (unfaulted runs), the *early fault matrix* (the first fault suites and the ToolSandbox timing study), the *control runs* (the source of the none, auto and Shepherd arms of the main matrix), the *main retail matrix* (the paper's retail results), the *replication run* (the A/A noise floor) and the *direct-API replication* (the retail F1 comparison with direct OpenAI models).

## Design

| File | Contents |
| --- | --- |
| [architecture.md](architecture.md) | How the verifier records each write, when it reads the state and what it does with each verdict, for the retail controller and the coding hooks, with a map of the code. |

## Results

| File | Contents |
| --- | --- |
| [results/retail.md](results/retail.md) | The main retail matrix: eight arms on the native, F1 and F3 suites, under the corrected, frozen and audited scorings, with the error analysis. |
| [results/retail_replication.md](results/retail_replication.md) | The replication run of five retail arms, its A/A noise floor and the outcome of each prediction. |
| [results/retail_direct_api.md](results/retail_direct_api.md) | The retail F1 comparison repeated with direct OpenAI agents, GPT-6.2 Astra and GPT-4.1 mini, on 7 tasks × 2 seeds. |
| [results/toolsandbox.md](results/toolsandbox.md) | The ToolSandbox timing study, which places the same read before the dependent call or at the end of the turn. |
| [results/toolsandbox_direct_api.md](results/toolsandbox_direct_api.md) | The timing study repeated with direct OpenAI agents on 14 scenario strata, plus a matched clean Astra pilot. |
| [results/natural_store_defect.md](results/natural_store_defect.md) | The definition, fixed before scoring, of the outcome that measures the catalog defect τ²'s own item-modification tool writes. |
| [results/gepa.md](results/gepa.md) | The GEPA search over the intent-extraction and preflight prompts, scored on fixed fixtures. |
| [results/coding.md](results/coding.md) | SWE-bench Pro with the real Claude Code and Codex against the coding predictions, including the hard-task block and the Codex fault block. |

## Result tables

[results/tables/](results/tables/) holds every CSV and JSON table that the write-ups cite. Each name starts with the experiment it belongs to. Some columns and values inside the generated tables keep the batch labels that were in use when the tables were written: `v2` is the early fault matrix, `v3` the control runs, `v4` the main retail matrix, `v5` the replication run, and `frontier` the direct-API replication.

| File | Contents |
| --- | --- |
| [retail_main_frozen_summary.csv](results/tables/retail_main_frozen_summary.csv) | Main matrix: frozen-scorer summary for every suite and arm. |
| [retail_main_paired_intervals.csv](results/tables/retail_main_paired_intervals.csv) | Main matrix: every paired contrast between arms, with frozen-routine intervals. |
| [retail_main_trial_metrics.csv](results/tables/retail_main_trial_metrics.csv) | Main matrix and control-run arms: one row per trial with trigger, reward, outcome, restoration, reads and cost. |
| [retail_main_qualification_trials.csv](results/tables/retail_main_qualification_trials.csv) | Main matrix: the per-trial metrics of the 930 new runs plus the repeat-qualification fallback counts. |
| [retail_main_fault_audit.csv](results/tables/retail_main_fault_audit.csv) | Main matrix: the audit register of every frozen F1/F3 positive in the reading arms (plus six control-run events), with the verdict and the sentence or action. |
| [retail_main_f1_paired_audit.csv](results/tables/retail_main_f1_paired_audit.csv) | Dependency F1 outcomes paired between the control runs and the main matrix, raw and audited. |
| [retail_main_catalog_gate_native_audit.csv](results/tables/retail_main_catalog_gate_native_audit.csv) | Comparator replay: manual adjudication of the native MISMATCHes on shared inputs. |
| [retail_main_catalog_gate_safety.csv](results/tables/retail_main_catalog_gate_safety.csv) | Comparator replay: the still-wrong F1/F3 checkpoints, checked for false MATCHes. |
| [retail_main_catalog_gate_transitions.csv](results/tables/retail_main_catalog_gate_transitions.csv) | Comparator replay: verdict counts by suite and arm for the archived, control-run and candidate comparators. |
| [retail_main_gate_transitions.csv](results/tables/retail_main_gate_transitions.csv) | Comparator replay: verdict transitions between comparators on shared inputs, with missing-input flags. |
| [retail_main_verdict_transitions.csv](results/tables/retail_main_verdict_transitions.csv) | Comparator replay: verdict transitions by evidence source (saved, reconstructed or local reads). |
| [retail_main_scoped_replay.csv](results/tables/retail_main_scoped_replay.csv) | Comparator replay: verdicts on first writes by suite and arm for each comparator and evidence source. |
| [retail_main_native_mismatch_audit.csv](results/tables/retail_main_native_mismatch_audit.csv) | Comparator replay: review notes on each native MISMATCH from the archived and candidate comparators. |
| [retail_main_new_match_audit.csv](results/tables/retail_main_new_match_audit.csv) | Comparator replay: manual review of checkpoints whose control-run verdict was UNKNOWN or MISMATCH and that a candidate replay scored MATCH. |
| [retail_main_catalog_state_conflicts.csv](results/tables/retail_main_catalog_state_conflicts.csv) | Comparator replay: checkpoints that the candidate scored MATCH on local reads although the stored order line's price or options disagree with the catalog. |
| [retail_main_natural_store_results.json](results/tables/retail_main_natural_store_results.json) | Natural store defect outcome for every suite and arm of the main matrix. |
| [retail_main_natural_store_historical_controls.json](results/tables/retail_main_natural_store_historical_controls.json) | The same outcome for the control-run arms. |
| [retail_main_natural_store_reward_check.json](results/tables/retail_main_natural_store_reward_check.json) | The task 36 check that official reward stays 1.0 despite the catalog defect. |
| [retail_main_presentation_evidence.json](results/tables/retail_main_presentation_evidence.json) | Summary intervals for the paper and slides: ToolSandbox timing, comparator replay, natural defect and GEPA. |
| [retail_controls_paired_intervals.csv](results/tables/retail_controls_paired_intervals.csv) | Control runs against the early fault matrix: single-matrix and paired intervals. |
| [retail_controls_trace_index.csv](results/tables/retail_controls_trace_index.csv) | Control runs: an index of every counted outcome with its trace record and evidence. |
| [retail_direct_api_summary.csv](results/tables/retail_direct_api_summary.csv) | Direct-API retail: one row per actor and arm, raw, audited and with confirmed misses. |
| [retail_direct_api_trials.csv](results/tables/retail_direct_api_trials.csv) | Direct-API retail: one row per trial. |
| [retail_direct_api_paired.csv](results/tables/retail_direct_api_paired.csv) | Direct-API retail: paired contrasts between arms. |
| [retail_direct_api_audit.csv](results/tables/retail_direct_api_audit.csv) | Direct-API retail: the keep-or-remove decision for each frozen positive. |
| [retail_direct_api_audit_evidence.json](results/tables/retail_direct_api_audit_evidence.json) | Direct-API retail: the saved sentence and state behind each audited positive. |
| [retail_direct_api_missed_claims.csv](results/tables/retail_direct_api_missed_claims.csv) | Direct-API retail: the false claims the later screen found. |
| [retail_direct_api_missed_evidence.json](results/tables/retail_direct_api_missed_evidence.json) | Direct-API retail: the delivered text and state behind each missed claim. |
| [retail_direct_api_natural_store.json](results/tables/retail_direct_api_natural_store.json) | Direct-API retail: the catalog-defect scan of eligible writes. |
| [retail_direct_api_receipt.json](results/tables/retail_direct_api_receipt.json) | Direct-API retail: metering, provider, request statuses and reviewer coverage. |
| [retail_direct_api_cost_inputs.csv](results/tables/retail_direct_api_cost_inputs.csv) | Main-matrix F1 traces repriced at GPT-4.1 mini and Astra rates, the cost input for the direct-API design. |
| [retail_direct_api_four_arm_cost_inputs.csv](results/tables/retail_direct_api_four_arm_cost_inputs.csv) | The same repricing for the approved four-arm design. |
| [toolsandbox_direct_api_runs.csv](results/tables/toolsandbox_direct_api_runs.csv) | Faulted direct-API ToolSandbox pilot: one row per run with outcomes, similarity and token cost. |
| [toolsandbox_direct_api_clean_runs.csv](results/tables/toolsandbox_direct_api_clean_runs.csv) | Clean Astra ToolSandbox pilot: one row per run. |
| [gepa_confirmation_cases.csv](results/tables/gepa_confirmation_cases.csv) | GEPA: seed and selected prompt scores on each held-out case. |

## Predictions written before each block ran

These files are records made before the runs, so I have not edited their bodies. Some open with a one-line note that maps the old experiment names in the body to the current ones.

| File | Contents |
| --- | --- |
| [predictions/retail_replication.md](predictions/retail_replication.md) | Predictions P1–P5 and the decision rule for the replication run. |
| [predictions/retail_direct_api.md](predictions/retail_direct_api.md) | The design and cost inputs of the direct-API retail replication. |
| [predictions/coding.md](predictions/coding.md) | Predictions P1–P5 for the main coding run. |
| [predictions/coding_hard_tasks.md](predictions/coding_hard_tasks.md) | Predictions H1–H3 for the hard-task coding block. |
| [predictions/codex_fault.md](predictions/codex_fault.md) | Predictions C1–C3 for Codex under the silent edit fault. |

## Audits

| File | Contents |
| --- | --- |
| [audits/early_fault_matrix_trace_audit.md](audits/early_fault_matrix_trace_audit.md) | The early fault matrix rescored with revised claim and recovery rules and checked by hand, including the ToolSandbox timing runs. |
| [audits/retail_controls_trace_audit.md](audits/retail_controls_trace_audit.md) | A trace-by-trace audit of what the frozen scorer counted in the control runs. |
| [audits/retail_controls_paired_comparison.md](audits/retail_controls_paired_comparison.md) | The control runs and the early fault matrix side by side under one frozen scorer. |

## Frozen batch manifests

Each manifest lists the task, seed, fault and arm assignments of one batch. The batch runner refuses to resume when a manifest differs from the copy saved in its output folder, so I kept them exactly as frozen, including their internal references to old file names.

| File | Batch |
| --- | --- |
| [manifests/early_fault_matrix.json](manifests/early_fault_matrix.json) | Early fault matrix (2,880 runs), including the ToolSandbox timing groups |
| [manifests/retail_controls.json](manifests/retail_controls.json) | Control runs (1,984 runs) |
| [manifests/retail_main.json](manifests/retail_main.json) | Main retail matrix (930 runs) |
| [manifests/retail_replication.json](manifests/retail_replication.json) | Replication run (806 runs) |

## Trace excerpts

| File | Contents |
| --- | --- |
| [traces/retail_and_toolsandbox.md](traces/retail_and_toolsandbox.md) | Verbatim excerpts of retail F1 pairs and the ToolSandbox cellular case, with how the faults change the store and where the controller acts. |
| [traces/coding.md](traces/coding.md) | Verbatim SWE-bench Pro excerpts from Claude Code and Codex, with the hook flow. |
