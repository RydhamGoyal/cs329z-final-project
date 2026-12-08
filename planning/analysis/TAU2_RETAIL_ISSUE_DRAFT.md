# Retail multi-item modification writes the final variant's price and options to other items

**Benchmark revision** `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f`

A successful `modify_pending_order_items` call can persist mismatched item IDs and metadata. The validation loop looks up each replacement as `variant` and computes the correct payment difference. The subsequent persistence loop updates each row's item ID but reuses `variant` from the final validation iteration for every price and options assignment.

## Reproduce locally

Use the original retail database and run the following call in a fresh environment. It is the reference item modification for task 36. Then read the order and the three replacement variants independently.

```python
from tau2.runner import build_environment

env = build_environment("retail")
env.make_tool_call(
    "modify_pending_order_items",
    order_id="#W9348897",
    item_ids=["6117189161", "7453605304", "3799046073"],
    new_item_ids=["6700049080", "5320792178", "3234800602"],
    payment_method_id="credit_card_8853416",
)
order = env.make_tool_call("get_order_details", order_id="#W9348897")
for row in order.items:
    if row.item_id in {"6700049080", "5320792178", "3234800602"}:
        variant = env.make_tool_call("get_item_details", item_id=row.item_id)
        print(row.item_id, row.price, variant.price, row.options, variant.options)
```

The order read reports $46.66 and the red T-shirt's options for both the Action Camera and Desk Lamp. The camera's catalog variant is 4K, waterproof and black at $466.75. The lamp's catalog variant is black with medium brightness and an AC adapter at $135.24. The T-shirt row is correct.

The DB evaluator builds the gold state by executing the same reference call. In a saved task 36 trajectory, the actual and gold databases contained the same catalog contradictions, the recomputed DB reward was 1.0, and the saved official reward was also 1.0. Correcting only the affected metadata on an in-memory gold order changed its DB hash. This makes historical scores revision-dependent if the defect is corrected.

The expected behavior is for each persisted row to use the variant validated for that row. A regression can modify at least two products with different prices and option keys, read the order, and compare each changed row with its own catalog variant. A single-item control should continue to pass. Return and exchange keep the original order-line records, so they do not exercise this persistence loop.

Prepared by Rydham Goyal. Draft for review.
