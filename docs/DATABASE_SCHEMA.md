# Database layout

Alembic revision 001 owns two application tables.

| Table | Identity | Purpose |
| --- | --- | --- |
| records | id | project, indexed kind and creation time, JSON data, optional encrypted secret, schedule due time and lease expiry |
| batches | run and phase | requested count and feature rows for initial or confirmation observations |

Times are Unix seconds. Application code scopes public reads by project and kind before following a run reference. Batch reads require an authorized run. Only internal workers load an unscoped job by ID. Project isolation is enforced in the application. There is no PostgreSQL row-level policy.

Endpoint records own schedule settings and optional encrypted keys. Suite records are immutable versions. A baseline is a completed HEALTHY run without a parent reference. A comparison points to its baseline, endpoint and suite. An incident points to its run. Audit entries record successful changes without payloads. Hook secrets are encrypted separately. Benchmark records contain aggregated results.

LangGraph owns its checkpoint tables and initializes them in PostgreSQL at worker startup on the first investigation. SQLite development uses a separate graph.db. Back up both stores together. The dashboard lists the most recent 100 project runs. Evidence can also be fetched directly by run ID.
