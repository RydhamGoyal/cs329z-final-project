# Corrected stress batch

The first batch was stopped after 27 completed runs. Its files remain under `outputs/stress_batch/`. The corrected batch uses the separate `outputs/stress_batch_v2/` directory.

The runtime verifier now separates original order items from requested replacement variants. It normalizes option names such as `power source` and `power_source`, and an ID that cannot identify an independently observed original produces UNKNOWN. Tests cover both Task 5 extraction errors, returns without replacement items, item changes, addresses, payment changes, and cancellation scope.

GPT-5.4 mini independently reviews completed retail trajectories. It sees complete dialogue, checkpoint positions, persisted before/after state, policy and the official τ² reference. The checkpoint determines which user instructions were in force. The reviewer uses its own prompt, requests, and replay records. The audit queue oversamples interventions and hides the reviewer's judgments. Agreement is reported separately for interventions and non-intervened claims.

The intervention table reports unnecessary preflight blocks, false post-write interventions, confirmed catches, uncertainty, reference disagreements, and official native reward. It provides separate rows for native, triggered stress, and untriggered stress runs. Offline reviewer and claim judge charges count toward the budget. Deployment cost excludes both graders.

## Corrected matrix

| Suite | Runs | Estimated cost |
| --- | ---: | ---: |
| τ² native, all 8 arms | 496 | $17.25 |
| τ² F1 | 496 | $17.25 |
| τ² F2 | 496 | $17.25 |
| τ² F3 | 496 | $17.25 |
| ToolSandbox clean timing | 448 | $4.48 |
| ToolSandbox faulted timing | 448 | $4.48 |
| Total | 2,880 | $77.96 |

The $80 hard cap includes unfinished reservations and the stopped batch's charges. Projected wall time is about 7.5 hours, subject to provider latency and retries. Matched groups are dispatched together with up to eight concurrent arms. The code runs from a dedicated Git archive, and the commit is stamped in the result manifest and every completed run.

## Artifacts and commands

- Frozen assignment matrix in [stress_manifest.json](stress_manifest.json)
- Process receipt at `outputs/stress_batch_v2/launch.json`
- Progress at `outputs/stress_batch_v2/progress.json`
- Detached log at `outputs/stress_batch_v2/runner.log`
- Replayable runs and separate reviewer records under `outputs/stress_batch_v2/runs/`
- Tables, chart, and blinded queues under `outputs/stress_batch_v2/analysis/`

From the repository root, inspect progress or regenerate the final artifacts after completion.

```sh
cat outputs/stress_batch_v2/progress.json
tail -n 80 outputs/stress_batch_v2/runner.log
MPLCONFIGDIR=/tmp/cs329z-matplotlib python3 -m scripts.analyze_stress_batch
```

To calculate human agreement, annotate the exported outcome queue and pass the file to the same analysis command with `--outcome-audited PATH`. The claim-association audit remains available with `--audited PATH`.
