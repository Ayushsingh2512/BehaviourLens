# Low-level design

| Boundary | Implementation | Important contract |
| --- | --- | --- |
| Request admission | api.py | Input limits and project role checks run before SQL work. Pg tenant role is transaction-local. |
| Provider access | providers.py | Resolve approved public destinations, pin custom egress, apply time and response size caps, and normalize usage. |
| Measurement | probes.py, workflow.py | Freeze exact probes and provider settings. Use phase-specific seeds in the simulator. Pool family data into complete equal-weight blocks. |
| Inference | reliability.py | The block comparator sees measurements. Decisions require statistical significance and a material effect. Shared baseline uncertainty is retained within each comparison. |
| Durable control | workflow.py | Graph state and SQL effects are separate. Idempotent transitions and phase keys make replay observable. |
| Scheduling | jobs.py | SQL decides what is due. Redis wakes workers. One sweep checks schedules, abandoned leases, alerts and eligible archival. |
| Delivery | operations.py | Stable event identity and signed exact bytes. Status records attempts and retry delay. |
| Evidence reads | api.py, archival.py | Resolve project and run before retrieving phase. Run detail returns original observations regardless of storage tier. |

The campaign transport in live_eval/transport.py wraps only the measurement boundary. The offline recipe stays in the campaign record and runner. Its provider ledger persists cooldown, attempts and reserved tokens independently of graph checkpoints.

## Investigation transitions

```mermaid
stateDiagram-v2
  [*] --> Monitor
  Monitor --> Report: invalid or insufficient
  Monitor --> Compare: quality permits
  Compare --> Report: no candidate
  Compare --> Candidate: material signal
  Candidate --> Quality
  Quality --> Report: insufficient quality
  Quality --> Budget
  Budget --> Select: enough capacity
  Budget --> Insufficient: exhausted
  Select --> Confirm: selected families
  Select --> Insufficient: no fitting family
  Insufficient --> Report
  Confirm --> Classify
  Classify --> Incident: CONFIRMED
  Classify --> Report: inconclusive or operational
  Incident --> Report
  Report --> Notify
  Notify --> [*]
```

A baseline run follows Monitor and Compare and has no reference. A monitoring run uses first-panel measurements for screening and reserves an independent second panel for confirmation. Model and measurement changes invalidate incompatible hashes. The ref look counter is consumed at enqueue, including attempts that later fail. Terminal reports, incidents and notifications can be read independently of the worker process.

## Worker failure recovery

```mermaid
sequenceDiagram
  participant Beat
  participant Worker
  participant DB as SQL records and batches
  participant Graph as Checkpoint
  Beat->>Worker: Deliver due run
  Worker->>DB: Claim lease if expired
  Worker->>Graph: Read persisted state
  alt Completed phase exists
    Worker->>DB: Reuse observations
  else No phase reservation exists
    Worker->>DB: Atomically reserve quota and phase
    Worker->>DB: Persist observations after dispatch
  else Reservation exists with no observations
    Worker->>DB: Record bounded failure and avoid redispatch
  end
  Worker->>Graph: Commit next checkpoint
  Worker->>DB: Clear lease at terminal state
```

An expiry can delay retries. The system cannot know whether an upstream provider accepted a call between phase reservation and observation commit.
# Audit invariants

Routine scheduling cannot enqueue a campaign endpoint. PostgreSQL default suite creation relies on primary-key conflict handling. The first reference and the confirmation reference occupy distinct `Batch` phases, and comparison evidence records block counts and corrected p-values. On recovery the graph reuses a recorded phase and treats an unrecorded dispatch as ambiguous. [Recovery checks](FAILURE_RECOVERY_REPORT.md)
