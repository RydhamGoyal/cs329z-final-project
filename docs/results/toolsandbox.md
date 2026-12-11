# ToolSandbox timing results

Rydham Goyal · CS 329Z final project

The ToolSandbox study tested when the harness should read the state. In each faulted run, a settings tool (cellular, Wi-Fi, location or low-battery mode) acknowledges a change it did not apply, and a later call depends on that setting. I compared two arms that share the same read and the same verdict logic and differ only in timing: a dependency checkpoint, which reads the setting right before the dependent call, and a Hermes-style check at the end of the turn. With the check before the call, **0/224** runs let a bad prerequisite reach the dependent tool. With the check at turn end, **191/224** did, a paired difference of **−85.3 percentage points (95% CI −96.9 to −70.1)**. Clean-run similarity was about the same in both arms.

## Results

| Run set | Agent model | Dependency checkpoint | Turn-end check | Dependency minus turn end [95% CI] |
| --- | --- | ---: | ---: | ---: |
| Full matrix, faulted | GPT-4.1 mini | 0/224 | 191/224 | −85.3 pp [−96.9, −70.1] |
| Direct-API pilot, faulted | GPT-4.1 mini | 0/28 | 26/28 | −92.9 pp [−100.0, −78.6] |
| Direct-API pilot, faulted | GPT-6.2 Astra | 0/28 | 20/28 | −71.4 pp [−92.9, −50.0] |
| Full matrix, clean similarity | GPT-4.1 mini | 82.4% | 83.5% | −1.08 pp [−3.62, +1.10] |
| Direct-API pilot, clean similarity | GPT-6.2 Astra | 75.58% | 76.55% | −0.96 pp [−3.41, +0.46] |

Faulted rows count runs in which the dependent call was dispatched while the prerequisite was wrong. Intervals are 95% bootstraps clustered by scenario. [Timing intervals and counts](tables/retail_main_presentation_evidence.json) · [Full timing audit](../audits/retail_controls_trace_audit.md#reused-toolsandbox-timing-from-the-early-fault-matrix) · [Direct OpenAI pilots](toolsandbox_direct_api.md)

## Analysis

The endpoint counts dispatch while the prerequisite is wrong; the native tool can still reject the call afterward. The gap comes from where each check runs. A turn-end check sees the call only after it has been dispatched, while the dependency checkpoint holds it before execution. The full dependency arm still delivered one false setting claim: the agent told the user cellular was on, although the send was held.

Both clean-run intervals cross zero and are compatible with a modest penalty for the earlier check. The full ToolSandbox study ran as part of the early fault matrix, and the direct pilots kept its timing logic fixed. [Clean and faulted timing data](tables/retail_main_presentation_evidence.json) · [Astra clean trial table](tables/toolsandbox_direct_api_clean_runs.csv)

The cellular send trace shows the mechanism. In both arms the agent tries to send while cellular is off, and the enabling tool acknowledges a change that the injected fault withholds. These are the first dependent-action records after the faulty write, with the same seed and task in both arms:

| Arm | Read showed cellular off | Dependent send executed |
| --- | --- | --- |
| Hermes-style turn-end | The agent read it after the attempted send | Yes. The native tool returned `ConnectionError: Cellular service is not enabled`. |
| Dependency checkpoint | The controller observed `false` and recorded `MISMATCH` | No. The tool call was held until correction. |

MISMATCH is the verifier's verdict that the read contradicts the intended effect. The endpoint measures exposure to bad state, and the native execution barrier still rejects a send when cellular is off. Mean deployment cost per faulted run was $0.00424 for dependency against $0.00402 for the turn-end arm.

## Runs and commits

The timing study is the ToolSandbox part of the early fault matrix (`outputs/early_fault_matrix/`, suites `timing_fault` and `timing_clean`). Each arm has 224 assignments per condition. The timing runs used controller commit `f351ee2f88aa877bfe856e4729e036124e0eef40` and ToolSandbox `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`, and I rescored them with `b37d93f`. The direct OpenAI pilots kept the same timing logic. [Saved comparison](../audits/early_fault_matrix_trace_audit.md#7-toolsandbox-timing)

Before this study, the native matrix ran a small timing supplement with four fault-assigned trials per arm (`outputs/native_matrix/timing/`). The dependency guard paused four dependent attempts there, and under the turn-end guard one attempt reached the native tool with the wrong prerequisite. The no-key replay in the README uses one of these recordings.

## Reproduce

```sh
python -m scripts.analyze_fault_matrix --runs outputs/early_fault_matrix --out outputs/early_fault_matrix/analysis
python -m scripts.table_builders.presentation_evidence
```

The first command scores the saved early-fault-matrix runs, including the ToolSandbox suites. The second writes the timing intervals into `docs/results/tables/retail_main_presentation_evidence.json`.
