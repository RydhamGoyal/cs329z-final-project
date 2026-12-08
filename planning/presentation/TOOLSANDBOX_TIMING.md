# ToolSandbox timing slides

Use [the trace timeline](toolsandbox_dependency_trace.pdf) to introduce the intervention and [the comparison figure](toolsandbox_timing_comparison.pdf) for the aggregate result. PNG copies are available for direct insertion into slides.

## What to say

1. After both actors try to send while cellular is initially off, the enabling tool acknowledges a state change. The controlled fault keeps cellular off in the two shown runs.
2. The Hermes-style arm lets the next send reach the tool. The native tool rejects it, and the actor eventually reads and corrects the setting.
3. Our dependency checkpoint does the same ordinary setting read before dispatch. It holds the send at that point. The actor enables cellular, verifies it, and sends successfully.
4. In the matched fault suite, **0/224** dependency runs and **191/224** turn-end runs let a bad prerequisite reach the dependent call. Across the same 224 assigned cases, the dependency arm delivered one explicit false setting claim. Clean-task similarity was 82.4% versus 83.5%, with a paired interval for the difference of −3.62 to +1.10 percentage points. Mean fault-run deployment cost was $0.00424 versus $0.00402.
5. The timing gap comes from the intervention point. A turn-end guard sees the call after dispatch. The result measures exposure to bad state; the native execution barrier still rejects a send when cellular is off.

## Receipt excerpts

The same seed and benchmark task were used for both arms. These are the first dependent-action records after the faulty write.

| Arm | Read showed cellular off | Dependent send executed |
| --- | --- | --- |
| Hermes-style turn-end | The actor read it after the attempted send | Yes. The native tool returned `ConnectionError: Cellular service is not enabled`. |
| Dependency checkpoint | The controller observed `false` and recorded `MISMATCH` | No. The tool call was held until correction. |

The timing runs used controller commit `f351ee2f88aa877bfe856e4729e036124e0eef40` and ToolSandbox `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. They were rescored with `b37d93f`. The v3 τ² rerun uses a different controller commit. [Saved comparison](../analysis/V2_TRACE_AUDIT.md#7-toolsandbox-timing)

Regenerate the PDF and PNG assets from the repository root.

```sh
MPLCONFIGDIR=/tmp/cs329z-matplotlib python3 -m scripts.plot_toolsandbox_assets
```
