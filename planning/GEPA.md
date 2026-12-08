# Direct OpenAI prompt experiment

Keep the comparator, reads, claim detector and retry policy fixed. Optimize the structured intent prompt and the preflight prompt in separate searches. Score the intent prompt through the fixed comparator using ordinary read fixtures. Score preflight on explicit authorization and withheld consent. In both searches track incorrect approvals or MATCH verdicts, incorrect blocks or MISMATCH verdicts, abstentions and invalid responses separately. Evaluate the confirmation set once for the selected prompt and the seed prompt. This is a component experiment on fixed contexts. The fixtures do not measure live task reward or cover the full range of native preflight decisions.

The generator ran native retail tools and the F1 overlay for 18 τ² train tasks. It used three additional synthetic payment-change tasks because the pinned train split has no reference action for that tool. Each of the development, selection and confirmation sets contains seven disjoint task groups and 35 cases, 21 intent and 14 preflight. The native customer identities are also disjoint. None of the v3 task IDs enters the search. The dialogues are controlled confirmations constructed from the task and the tool arguments. Treat results on this small fixture suite as exploratory, especially for nuanced consent and mixed-order requests. [Dataset builder](../scripts/build_gepa_retail_cases.py)

The API catalog returned GPT-4.1 mini, GPT-6.2 Sol and GPT-6.2 Astra using the configured file key. The harness explicitly uses the direct OpenAI API with GPT-4.1 mini for the task and GPT-6.2 Sol at medium reasoning for reflection. It records the provider, actual model, request hash, response and token usage. It uses a separate per-request reservation ledger and disables transport retries. A conservative budget using up to 1,500 evaluations per prompt, at most 60 proposed candidates across searches, plus confirmation is about **$11–13**, with a **$15 hard cap**. The estimate uses uncached rates and includes output reasoning tokens within the reflection ceiling. The harness was dry-run against the case files and its GEPA 0.1.4 interface was exercised with a stub reflector. No inference was requested. [Harness](../scripts/optimize_retail_prompts.py) · [GEPA interface](https://gepa.dev/guides/quickstart/) · [OpenAI pricing](https://developers.openai.com/api/docs/pricing)

Build or inspect without an API key, using the pinned τ² package environment:

```sh
../tau2-bench/.venv/bin/python -m scripts.build_gepa_retail_cases \
  --tau2 ../tau2-bench --out outputs/evidence/gepa-retail
../tau2-bench/.venv/bin/python -m scripts.optimize_retail_prompts \
  --cases outputs/evidence/gepa-retail
```

Install `gepa==0.1.4` in the isolated optimization environment before an authorized search. The harness requires an explicit `--execute`, a new output directory, and a dollar cap for billable calls. Check access again before that run because GPT-4.1 mini is listed as deprecated. [OpenAI model catalog](https://developers.openai.com/api/docs/models/all)
