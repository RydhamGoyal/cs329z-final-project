# Addendum: hard-task block (written after the main-run results, before this block ran)

*Results: the hard-task section of [docs/results/coding.md](../results/coding.md).*

*Kept as written before the run. CODING_PREREGISTRATION.md is now [coding.md](coding.md).*

Written 2026-12-09 ~06:35 PST. This block was added **after** seeing main-run results and is labeled as such everywhere it is reported.

## Why

The 40-task sample turned out to be near the ceiling for GPT-6 Luna: shipped Claude Code passed 37/40 clean. The calibration that was meant to rule this out was misread: 25 of its 40 episodes had ended on HTTP 429, and the 15 valid ones were all solved. Near the ceiling neither the fault's harm nor the loop's benefit can show.

## Design

The 20 Python tasks of SWE-bench Pro's own HARD-51 subset (`v2/hard51_ids.txt`; 3 overlap the 40-task sample). Claude Code 2.1.340, GPT-6 Luna, everything else as in CODING_PREREGISTRATION.md. Arms shipped and loop (readback + tests at stop), conditions clean and F1: 80 episodes. Same validity rule (`coding/valid.py`).

## Predictions

- **H1.** Shipped clean passes fewer hard tasks than the main sample's 37/40.
- **H2.** Under F1, shipped passes fewer hard tasks than shipped clean.
- **H3.** Under F1, loop passes more hard tasks than shipped.

With 20 tasks, only differences of roughly 20 points or more are distinguishable from zero.
