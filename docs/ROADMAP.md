# Delivery status

## Current implementation

- Two-panel versioned references, guarded measurements, a fixed default policy and an opt-in sensitivity profile.
- Conditional independent confirmation, per-reference look budgets and durable LangGraph checkpoints.
- SQL quota reservations, signed retries, scoped history pagination, PostgreSQL tenant roles and archive read-through.
- Next.js operator workflows, simulator interventions and a recorded demonstration.

See [measured results and verification](FINAL_ENGINEERING_REPORT.md) and the [decision book](SYSTEM_DESIGN_DECISIONS.md).

## Remaining production work

- Verify real provider models, controls, rate limits and billing with authorized credentials.
- Validate longer-duration operation under realistic regional provider delays, correlated degradation and reserve exhaustion.
- Separate database identities across API, worker and migration processes. Add managed identity, key rotation, backup restoration tests, and an external metrics and telemetry pipeline.
- Establish legal evidence retention and external archive needs before deleting retained observations.
- Test semantic scoring on broader domain-labeled entailment and train against a new calibration split before changing floors again.
- Choose an external deployment target and verify its production topology before exposing public access.
