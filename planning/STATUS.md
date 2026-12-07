# Project status

## Development pilot completed

- **τ²-Bench retail** ran five no-oversight development tasks on `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f`, with `openai/gpt-4.1-mini` through OpenRouter. Official reward was 1 on two of five. All five saved traces passed strict environment replay. A separate native evaluator smoke test on task 3 returned one natural-language assertion check through `openrouter/openai/gpt-5.4-mini`, as expected. It ended with official reward 0. Actor and user model usage is recorded in the traces. The assertion judge charge is excluded from the current cost projection.
- **ToolSandbox** ran three native scenarios at `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. Official similarity was 1.000 for creating a reminder, 0.951 for cellular-off messaging, and 0.667 for modifying the latest reminder. ToolSandbox needed Python 3.12.8, `httpx==0.27.2` for its shipped OpenAI SDK, and `truststore==0.10.4` for the local certificate chain. The existing project suite passed 34 tests, and `tau2 check-data` passed.
- **Census** found four wrong proposals in nine write attempts and two false success claims in six completion claims. It found no confirmed storage mismatch after a correct proposal and no ambiguous commit opportunity in this small development sample. τ² supplied reconstructed state through strict replay and ToolSandbox supplied recorded live snapshots. [Trace manifest](../outputs/final_pilot/manifest.json) · [Census and labels](../outputs/final_pilot/census.md)
- **Credentials:** The existing funded OpenRouter key authenticated and the requested OpenAI model worked through both benchmarks. The `/key` endpoint reported **$181.89 of the $200 key limit remaining** before the pilot. The account-wide credits endpoint returned HTTP 403 with the available key. The separately configured OpenAI-compatible endpoint timed out, so its key remains unverified. No credential values were written to the logs or artifacts. [OpenRouter key limits](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key)

Use **τ² retail as Tier 1 anchor**. It has 31 unused official test IDs with a reference write, including 22 that do not need the assertion judge. The initial ToolSandbox screen found 25 unaugmented non-alt candidates with a native read/write pair before grouping related cases and excluding development families. Keep the ToolSandbox reminder case as the repair walkthrough and ToolSandbox as the transfer benchmark. Confirm final eligibility before freezing test IDs.

## Pilot-based run estimates

No-oversight medians were **26.12 s and $0.02480 estimated** per τ² run and **7.51 s and $0.00156 provider-reported** per ToolSandbox run. Three concurrent processes or task workers completed successfully in both pilots. The table extrapolates from those medians at three workers. The ranges show sensitivity to 1–3× that baseline cost and duration. They exclude integration time, retries, the separate assertion judge, and GEPA search. Replace the ranges with observed oversight costs after the matched pilot. The matrix assumes up to 30 eligible IDs per benchmark, two seeds, and one clean plus one fault condition where eligible.

| Tier | Planned matrix | Runs | Projected spend | Projected wall time |
|---|---|---:|---:|---:|
| 1 | Six core arms on τ² | 720 | $18–54 | 1 h 45 min–5 h 15 min |
| 2 | Two extra τ² arms and up to eight arms on ToolSandbox | Up to 1,200 | $7.50–22.50 | 1 h 15 min–3 h 45 min |
| 3 | Four added variants on the anchor benchmark | Up to 480 | $12–36 plus GEPA search | 1 h 10 min–3 h 30 min plus search |

Run a small balanced live comparison before the full matrix. Use measured spend to set concurrency and decide how far to proceed. The existing key allowance is a ceiling for that credential. Account-wide credits can impose a separate cap.

## Reproducibility and open checks

| Check | Status |
|---|---|
| Provider and native scoring | Both baselines completed. The pinned ToolSandbox role uses the official scenario runner and changes only the provider selection and explicit sampling settings. [ToolSandbox pilot script](../scripts/toolsandbox_pilot.py) |
| Request recording | ToolSandbox captured 21 request/response pairs across the actor and user simulator. Their canonical request hashes validate offline. τ² currently retains raw actor and user completions. Exact provider requests and the separate judge completion need transport-level capture for strict replay. |
| No-key replay after steering | Pending. Future live acceptance runs must record the response to the actual steering message. Exact replay needs the same inputs, clocks, generated IDs and event order. Validate recorded paths from a fresh process before promising them to graders. |
| Evaluation design | Tier 1 rule-based. Hold the GEPA additions until core runs finish. Freeze task manifest, thresholds, margins and evaluation arms before held-out execution. The census has one reviewer. |
| Demo slides | [Outline drafted](presentation/OUTLINE.md). The chart, matched receipt excerpts, and measured failure example depend on Tier 1. |
| Next implementation | Core controller and matched arms, a paired acceptance case through ordinary tools, then the measured Tier 1 pilot. Hermes host integration follows the core results. |
| Final submission checks | Pending fresh-clone install, live run with a supplied key, no-key replay, figure regeneration, and Hermes plugin installation. |
