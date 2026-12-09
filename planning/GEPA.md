# Direct OpenAI prompt experiment

Keep the comparator, reads, claim detector and retry policy fixed. Optimize the structured intent prompt and the preflight prompt in separate searches. Score the intent prompt through the fixed comparator using ordinary read fixtures. Score preflight on explicit authorization and withheld consent. In both searches track incorrect approvals or MATCH verdicts, incorrect blocks or MISMATCH verdicts, abstentions and invalid responses separately. Evaluate the confirmation set once for the selected prompt and the seed prompt. This is a component experiment on fixed contexts. The fixtures do not measure live task reward or cover the full range of native preflight decisions.

The generator ran native retail tools and the F1 overlay for 18 τ² train tasks. It used three additional synthetic payment-change tasks because the pinned train split has no reference action for that tool. Each of the development, selection and confirmation sets contains seven disjoint task groups and 35 cases, 21 intent and 14 preflight. The native customer identities are also disjoint. None of the v3 task IDs enters the search. The dialogues are controlled confirmations constructed from the task and the tool arguments. Treat results on this small fixture suite as exploratory, especially for nuanced consent and mixed-order requests. [Dataset builder](../scripts/build_gepa_retail_cases.py)

The API catalog returned GPT-4.1 mini, GPT-6.2 Sol and GPT-6.2 Astra using the configured file key. The harness uses the direct OpenAI API with GPT-4.1 mini for the task and GPT-6.2 Sol at medium reasoning for reflection. It records the provider, actual model, request hash, response and token usage. The separate reservation ledger meters cache and reasoning usage. The API client disables transport retries. The configuration allows up to 1,500 evaluations per prompt and 60 proposed candidates total, under a **$15 hard cap**. The initial estimate was **$11–13** at uncached rates. The adapter passed a no-key evaluator and reflection smoke test before the recorded search began. [Harness](../scripts/optimize_retail_prompts.py) · [GEPA interface](https://gepa.dev/guides/quickstart/) · [OpenAI pricing](https://developers.openai.com/api/docs/pricing)

Build or inspect without an API key, using the pinned τ² package environment:

```sh
../tau2-bench/.venv/bin/python -m scripts.build_gepa_retail_cases \
  --tau2 ../tau2-bench --out outputs/evidence/gepa-retail
../tau2-bench/.venv/bin/python -m scripts.optimize_retail_prompts \
  --cases outputs/evidence/gepa-retail
```

The search uses `gepa==0.1.4` and `truststore` in the isolated optimization environment. The harness requires an explicit `--execute`, a new output directory, and a dollar cap for billable calls. GPT-4.1 mini is listed as deprecated. Both task and reflection calls succeeded in the current search. [Run receipt and state](LATEST.md) · [OpenAI model catalog](https://developers.openai.com/api/docs/models/all)

## Completed search

The direct OpenAI ledger metered $1.1178395 with zero outstanding reservations. On 21 held-out intent cases the baseline scored 0.876 and the selected prompt scored 0.962. Three cases improved and one worsened. The paired task-clustered difference was +0.086 [−0.076, +0.276]. Preflight scored 1.000 for each prompt on all 14 held-out cases. The optimized prompts were evaluated on recorded fixtures with the frozen comparator and retry policy. Live v4 used the seed prompts. [Case-level confirmation](analysis/GEPA_CONFIRMATION_CASES.csv) · [Paired summary](analysis/V4_PRESENTATION_EVIDENCE.json) · [Search ledger output](../outputs/gepa_retail_da01f8e.log)
