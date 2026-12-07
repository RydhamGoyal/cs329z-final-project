# Controller architecture

```mermaid
flowchart LR
    A[Actor proposes a write] --> B[Preflight approval]
    B -->|Allowed| C[Native tool executes]
    C --> D[Pending effects and evidence]
    E[User dialogue and confirmed intent] --> H[Compare expected and observed state]
    D --> F[Next dependent write or success draft]
    F --> G[Reuse fresh evidence or read state]
    G --> H
    H -->|Match| I[Continue]
    H -->|Mismatch| J[Pause, steer repair, or disclose]
    H -->|Unknown| K[Record uncertainty]
    B --> L[Audit receipts]
    G --> L
    J --> L
```

Preflight is informed by Claude Code Auto Mode. The tool boundary and steering comparison draw on Shepherd. Freshness and the turn-end control draw on Hermes. Structured decisions and audit receipts draw on Jev. The experiment varies when the controller obtains independent evidence while holding the verifier fixed in the timing comparison.
