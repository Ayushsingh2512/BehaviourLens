# Data flow

## Baseline creation

```mermaid
sequenceDiagram
  participant UI as Dashboard
  participant API as FastAPI
  participant DB as PostgreSQL
  participant W as Worker and graph
  participant P as Provider or simulator
  UI->>API: Collect baseline for endpoint and suite
  API->>DB: Freeze measurement configuration and enqueue
  W->>DB: Claim run and reserve phase one
  W->>P: Collect first reference panel
  W->>DB: Commit first observations
  W->>DB: Reserve separate reference confirmation phase
  W->>P: Collect second reference panel
  W->>DB: Record quality and terminal status
  UI->>API: Poll run evidence
```

## Probe execution and confirmation

```mermaid
sequenceDiagram
  participant Scheduler as Beat and Redis
  participant W as LangGraph worker
  participant DB as SQL
  participant P as Provider adapter
  Scheduler->>W: Run due investigation
  W->>DB: Verify baseline hash and look allowance
  W->>DB: Reserve call count and estimated spend
  W->>P: Dispatch interleaved probe blocks
  P-->>W: Normalized features and failures
  W->>DB: Persist screening observations
  W->>DB: Read first baseline panel
  W->>W: Compare complete blocks with correction
  opt Material evidence fits remaining budget
    W->>DB: Reserve targeted confirmation phase
    W->>P: Collect independent observations
    W->>DB: Compare against second baseline panel
  end
```

## Incidents and alerts

```mermaid
flowchart LR
  Decision[Replicated same-direction effect] --> Incident[Stable incident record]
  Incident --> Report[Evidence-backed run report]
  Report --> Dashboard[Dashboard]
  Report --> Outbox[Leased notification record]
  Outbox --> Sign[HMAC with timestamp and event ID]
  Sign --> HTTPS[Approved TLS receiver]
  HTTPS --> Outcome{Response}
  Outcome -->|Success| Ack[Record delivered]
  Outcome -->|Failure| Delay[Batch retry with backoff]
  Delay --> Outbox
```

Prompt text belongs to the suite. The observation path stores derived features rather than raw provider outputs. Upstream secrets are decrypted inside provider and webhook dispatch. Reports never include credentials.
