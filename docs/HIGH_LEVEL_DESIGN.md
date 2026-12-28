# High-level design

## System context

```mermaid
flowchart LR
  Operator[Operator] --> Dashboard[BehaviourLens dashboard]
  Dashboard --> API[FastAPI control plane]
  API --> Store[(Project state and evidence)]
  Scheduler[Celery Beat] --> Broker[(Redis)]
  Broker --> Worker[Celery worker]
  Worker --> Store
  Worker --> Model[Authorized model endpoint or simulator]
  Worker --> Receiver[Approved HTTPS webhook]
```

The operator registers a provider with a budget, then binds an immutable probe suite and baseline to a schedule. The control plane writes durable intent and provides recent and paginated reads. The worker owns measurement and dispatch. The detector only reads observation features. The simulator's selected mode is never an inference input.

## Component architecture

```mermaid
flowchart LR
  Web[Next.js and Recharts] --> Routes[FastAPI routes and Pydantic inputs]
  Routes --> Scope[Project auth and tenant transaction]
  Scope --> DB[(PostgreSQL records, quota, batches and archive)]
  Beat[Celery Beat] --> Queue[(Redis broker)]
  Queue --> Sweep[Schedule sweep]
  Sweep --> DB
  Sweep --> Graph[LangGraph investigation]
  Graph --> DB
  Graph --> History[(Private graph checkpoints)]
  Graph --> Measurements[Provider adapter and validators]
  Measurements --> Statistics[Block statistics]
  Graph --> Outbox[Durable notification]
  Outbox --> DB
```

The live evaluation CLI shares the graph and adapters. It qualifies exact providers and records quota reservations in a local ledger before each attempt. Campaign-scoped runs cannot dispatch through the ordinary scheduler. See [live methodology](LIVE_EXPERIMENT_METHODOLOGY.md).

The same engine also runs against SQLite with an in-process scheduler for local development. This mode omits database role enforcement and Redis. The separate components share the same Python codebase and SQL user-managed lifecycle.

## Deployment architecture

```mermaid
flowchart TB
  Browser[Local browser] --> Web[Loopback 3000 web]
  Browser --> API[Loopback 8000 API]
  subgraph Host[Docker Compose host]
    Web
    API
    DB[(Private PostgreSQL and volume)]
    Redis[(Private Redis)]
    Worker[Celery worker]
    Beat[One Beat instance]
    Migrator[Alembic migration job]
    API --> DB
    Migrator --> DB
    Beat --> Redis
    Worker --> Redis
    Worker --> DB
  end
  Worker --> External[Approved provider and webhook egress]
```

Compose has no multi-host failover or managed upgrades. A future deployment could use managed PostgreSQL, distinct process identities, distributed ingress quotas and external metrics, while keeping the same service boundaries. See [scalability](SCALABILITY_ANALYSIS.md) and [decisions](SYSTEM_DESIGN_DECISIONS.md).
## Validation context

The ordinary web/API path owns project actions and the worker owns durable investigations. The separate campaign CLI owns experimental interventions and billing eligibility and invokes the same graph. Process metrics use the operator credential while project dashboards use project-scoped APIs. [Requirements and verification](REQUIREMENTS_TRACEABILITY.md)
