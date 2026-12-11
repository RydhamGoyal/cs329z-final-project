# GEPA prompt experiment

This experiment asked whether GEPA prompt optimization could improve two prompts of the retail verifier while everything else stayed fixed: the intent-extraction prompt, which turns the confirmed request into the intended effect of a write, and the preflight prompt, which checks authorization before a write runs. I scored both on fixed dialogues and recorded read fixtures through the direct OpenAI API. On 21 held-out intent cases, the selected prompt raised the score from 0.876 to 0.962, with three cases improved and one worsened; the paired difference was +0.086 [−0.076, +0.276], so the improvement is not established. The preflight prompt scored 1.000 before and after on 14 held-out cases. The fixtures do not measure live task reward, and the [main retail matrix](retail.md) used the seed prompts. The search cost $1.1178395.

## Confirmation results

| Prompt | Held-out cases | Seed prompt | Selected prompt | Change |
| --- | ---: | ---: | ---: | --- |
| Intent extraction | 21 | 0.876 | 0.962 | +0.086 [−0.076, +0.276]; three improved, one worsened |
| Preflight | 14 | 1.000 | 1.000 | none |

The interval is a paired, task-clustered 95% bootstrap. [Case-level confirmation](tables/gepa_confirmation_cases.csv) · [Paired summary](tables/retail_main_presentation_evidence.json) · [Search ledger output](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/gepa_search/search.log)

## Design

The comparator, the reads, the claim detector and the retry policy stayed fixed. I optimized the structured intent prompt and the preflight prompt in separate searches. I scored the intent prompt through the fixed comparator using ordinary read fixtures, and the preflight prompt on explicit authorization and on withheld consent. MATCH and MISMATCH are the comparator's verdicts that a read confirms or contradicts the intended effect. Both searches tracked four outcomes separately: incorrect approvals or MATCH verdicts, incorrect blocks or MISMATCH verdicts, abstentions, and invalid responses. I evaluated the confirmation set once, for the selected prompt and for the seed prompt. This is a component experiment on fixed contexts, and the fixtures do not cover the full range of native preflight decisions.

## Cases

The case generator ran the native retail tools and the F1 overlay (the silent wrong write) for 18 τ² train tasks, and added three synthetic payment-change tasks because the pinned train split has no reference action for that tool. The development, selection and confirmation sets each contain seven disjoint task groups and 35 cases, 21 for intent and 14 for preflight. Their native customer identities are also disjoint, and no task ID from the control runs enters the search. The generator builds the dialogues as controlled confirmations from the task and the tool arguments. Results on this small fixture suite are exploratory, especially for nuanced consent and mixed-order requests. [Dataset builder](../../scripts/build_gepa_retail_cases.py)

## Models, budget and harness

The API catalog returned GPT-4.1 mini, GPT-6.2 Sol and GPT-6.2 Astra for the configured key. The harness calls the direct OpenAI API, with GPT-4.1 mini for the task and GPT-6.2 Sol at medium reasoning for reflection. For each call it records the provider, the actual model, a request hash, the response and token usage. A separate reservation ledger meters cache and reasoning usage, and the API client disables transport retries. The configuration allowed up to 1,500 evaluations per prompt and 60 proposed candidates in total, under a **$15 hard cap**, against my initial estimate of **$11–13** at uncached rates. The adapter passed a no-key evaluator and reflection smoke test before the recorded search began. [Harness](../../scripts/optimize_retail_prompts.py) · [GEPA interface](https://gepa.dev/guides/quickstart/) · [OpenAI pricing](https://developers.openai.com/api/docs/pricing)

The search uses `gepa==0.1.4` and `truststore` in a separate optimization environment. The harness requires an explicit `--execute`, a new output directory and a dollar cap before it makes billable calls. OpenAI lists GPT-4.1 mini as deprecated, but both the task and the reflection calls succeeded in this search. The completed search metered $1.1178395 on the direct OpenAI ledger, with zero outstanding reservations. [OpenAI model catalog](https://developers.openai.com/api/docs/models/all)

## Reproduce

To build the cases or inspect the harness without an API key, use the pinned τ² package environment:

```sh
../tau2-bench/.venv/bin/python -m scripts.build_gepa_retail_cases \
  --tau2 ../tau2-bench --out outputs/gepa_cases
../tau2-bench/.venv/bin/python -m scripts.optimize_retail_prompts \
  --cases outputs/gepa_cases
```

A billable search also needs `--execute`, a new output directory and a dollar cap.
