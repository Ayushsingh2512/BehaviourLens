# Modular monolith

```mermaid
flowchart LR
  Browser[Next.js dashboard] --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  Beat[Celery Beat] --> Redis
  Redis --> Worker[Celery worker]
  Worker --> DB
  Worker --> Graph[LangGraph]
  Graph --> DB
  Graph --> Measurements[Probe engine]
  Measurements --> Adapters[Provider adapters or simulator]
  Graph --> Tests[Statistical comparisons]
  Graph --> Notifications[Incident and webhook]
```

The API accepts scoped operations and writes an immediately due run. Beat delivers sweep tasks every ten seconds. Workers enqueue due schedules, reclaim expired leases and invoke the graph. All four backend processes including migration use one Python image. Browser requests go directly to the API on localhost.

| Module | Responsibility |
| --- | --- |
| api.py | Access checks, validated operations, public read models, readiness, metrics |
| db.py and migrations | SQLAlchemy mappings, sessions and schema revisions |
| probes.py | Versioned defaults, simulation and feature extraction |
| providers.py | Network policy, protocol translation, resource limits |
| reliability.py | Current block-based comparisons, power planning and independent confirmation |
| detector.py | Legacy comparator and descriptive trend functions |
| archival.py | Transactional archival and read-through of observation payloads |
| operations.py | Atomic reservations, signed delivery and retention |
| workflow.py | Reservations, graph nodes, checkpointing, evidence and delivery |
| jobs.py | Dispatch and periodic schedule processing |
| benchmark.py and validate*.py | Quick simulator check, split experiments and semantic evaluation |
| live_eval/ | Read-only account qualification, provider quota ledger, and guarded transport over the production graph |
| web | Client, charts, operator workflows and browser tests |

SQLite mode removes the broker and runs the same sweep in a thread. It is a single-process development option. Separate production workers use Redis and PostgreSQL. Monitoring and investigation calls share the same per-run budget.
