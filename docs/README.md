# Documentation

This folder holds the write-ups, audited tables and frozen inputs behind the [paper](../final_report/main.pdf). The [main README](../README.md) gives the install steps and the commands that regenerate each table. Paths below are relative to this folder.

The retail experiments ran in stages, and the file names follow them: the *native matrix* (unfaulted runs), the *early fault matrix* (the first fault suites and the ToolSandbox timing study), the *control runs* (the none, auto and Shepherd arms of the main matrix), the *main retail matrix* (the paper's retail results), the *replication run* (the A/A noise floor) and the *direct-API replication* (the retail F1 comparison with direct OpenAI models).

## Design

| File | Contents |
| --- | --- |
| [architecture.md](architecture.md) | How the verifier records each write, when it reads the state, and what it does with each verdict, for both the retail controller and the coding hooks. |

## Results

| File | Contents |
| --- | --- |
| [results/retail.md](results/retail.md) | The main retail matrix: eight arms on the native, F1 and F3 suites, with the frozen and audited tables and the error analysis. |
| [results/retail_replication.md](results/retail_replication.md) | The replication run of five retail arms, its A/A noise floor and the outcome of each prediction. |
| [results/retail_direct_api.md](results/retail_direct_api.md) | The retail F1 comparison repeated with direct OpenAI actors, GPT-6.2 Astra and GPT-4.1 mini, on 7 tasks × 2 seeds. |
| [results/toolsandbox.md](results/toolsandbox.md) | The ToolSandbox timing study, which places the same read before the dependent call or at the end of the turn. |
| [results/toolsandbox_direct_api.md](results/toolsandbox_direct_api.md) | The timing study repeated with direct OpenAI actors on a 14-scenario subset, plus a matched clean Astra pilot. |
| [results/natural_store_defect.md](results/natural_store_defect.md) | The catalog defect that τ²'s own item-modification tool writes, and the endpoint, defined before scoring, that measures it. |
| [results/gepa.md](results/gepa.md) | The GEPA search over the intent-extraction and preflight prompts, scored on fixed fixtures. |
| [results/coding.md](results/coding.md) | SWE-bench Pro with the real Claude Code and Codex, against the coding predictions, including the hard-task block and the Codex fault block. |
| [results/tables/](results/tables/) | Every CSV and JSON table that the write-ups cite. Each name starts with the experiment it belongs to. |

## Predictions written before each block ran

These files are records made before the runs, so I have not edited their bodies. Some of them open with a one-line note that maps the old experiment names in the body to the current ones.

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
| [audits/early_fault_matrix_trace_audit.md](audits/early_fault_matrix_trace_audit.md) | A trace audit of the early fault matrix, including the ToolSandbox timing runs. |
| [audits/retail_controls_trace_audit.md](audits/retail_controls_trace_audit.md) | A trace audit of the control runs under the frozen score. |
| [audits/retail_controls_paired_comparison.md](audits/retail_controls_paired_comparison.md) | A paired comparison of the control runs with the early fault matrix. |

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
| [traces/retail_and_toolsandbox.md](traces/retail_and_toolsandbox.md) | Verbatim excerpts of a retail F1 pair and the ToolSandbox cellular case, with notes on where the controller code acts. |
| [traces/coding.md](traces/coding.md) | Verbatim SWE-bench Pro excerpts from Claude Code and Codex, with the hook flow. |
