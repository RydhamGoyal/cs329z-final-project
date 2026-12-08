# Verify before a dependency or success claim

```mermaid
flowchart LR
    A[Actor proposes a write] --> B[Check authorization]
    B -->|Allowed| C[Native tool executes]
    C --> D[Record the write in the effect ledger]
    D --> E[Dependent action or success draft]
    E --> F[Reuse valid evidence or read the store]
    F --> G[Compare observed state with confirmed intent]
    H[Customer confirmation] --> G
    I[Ordinary catalog read for variant metadata] --> G
    G -->|Match| J[Continue]
    G -->|Mismatch| K[Hold the action or disclose the discrepancy]
    G -->|Unknown| L[Apply the operation's uncertainty policy]
    K --> M[Receipt for the write and evidence]
    L --> M
```

A write can invalidate earlier evidence for the same resource or a referenced record. Readback comes from ordinary benchmark tools. The catalog check verifies the metadata of changed order lines and grounds variants for exchange requests. The effect ledger remembers prior qualifications so an unchanged unsupported success assertion cannot trigger the same warning indefinitely.

The implementation borrows preflight from the Auto Mode design, steering from Shepherd, freshness from the Hermes ledger and structured decision rules from TypeSafe Jev. The timing contribution is checking at the first dependent action or success claim. [Design sources and baseline definitions](../PLAN.md)
