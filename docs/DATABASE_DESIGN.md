# Database design

```mermaid
erDiagram
  RECORDS ||--o{ BATCHES : run_id_logical
  BATCHES ||--o| OBSERVATION_ARCHIVE : run_and_phase
  RECORDS {
    string id PK
    string project
    string kind
    float created
    json data
    string secret
    float due
    float lease
  }
  BATCHES {
    string run PK
    string phase PK
    json rows
    int reserved
  }
  OBSERVATION_ARCHIVE {
    string run PK
    string phase PK
    bytes payload
    int count
    float archived
  }
  QUOTA {
    string project PK
    int day PK
    int calls
    bigint micros
  }
```

Live campaigns use existing project-scoped records for progress and a separate SQLite file for provider reservations and cooldowns. The CLI must share one ledger across its campaigns. API routes expose compact summaries and preserve RLS. No migration was added for live campaign records.

The archive foreign key is physical. Batch-to-run ownership, suite and reference IDs, and the incident's run link are application relationships. LangGraph owns its checkpoint tables outside the Alembic application schema. Public API transactions never query checkpoints. Back up records, archive and the checkpoint store together.

The history cursor combines creation time and ID for deterministic pagination. The project-kind-created index narrows recent reads. The kind-due index supports job polling. Data fields that change frequently stay in a JSON payload. For heavier range queries, normalize schedule references and split distinct entities into typed tables with foreign keys.

Revision 003 adds PostgreSQL policies and compressed observation archival. A migration role with permission to provision and grant the tenant role is required on PostgreSQL. SQLite provides no role isolation. The API sets the project with a bound SQL parameter and scopes the role to the transaction. Workers and migration credentials remain trusted. A distinct non-owner login per process remains a deployment hardening task.

The default archive age is 30 days for completed monitoring runs. The archive sweep handles bounded batches while retaining the original run identity. Baseline and unfinished evidence stay hot. Archival reduces hot payload size but does not delete historical evidence or reduce the database to a fixed bound. Downgrading with archived rows is blocked until data is restored.
# Tenant and concurrency audit

The default suite ID is deterministic within a project. PostgreSQL guards concurrent initialization with the records primary key and `ON CONFLICT DO NOTHING`. This does not remove the requirements for scoped roles, archived evidence constraints and a separate privileged worker boundary. [Traceability](REQUIREMENTS_TRACEABILITY.md) · [Database recovery evidence](FAILURE_RECOVERY_REPORT.md)
