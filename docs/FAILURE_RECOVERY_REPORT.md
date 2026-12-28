# Failure and recovery report

| Scenario | Status | Evidence |
| --- | --- | --- |
| Interrupted graph after a committed observation phase | VERIFIED | The checkpoint regression resumes from stored evidence, with a test double configured to fail if the provider dispatch is repeated. |
| Duplicate run invocation | VERIFIED | Existing and added native tests invoke the same run again and assert one incident or zero incidents as appropriate. |
| Candidate rejected by fresh confirmation | VERIFIED | A deliberate simulator condition changes between separate calls. The test records distinct phase IDs, verifies candidate evidence, and asserts no incident after the independent control returns. |
| Readiness under database or broker connection failure | PARTIALLY VERIFIED | Controlled HTTP readiness failures verify honest status responses. A native PostgreSQL 17.12 restart restored connectivity and RLS enforcement. Live application behavior during PostgreSQL or Redis interruption remains a separate distributed test. |
| Reservation during interruption | PARTIALLY VERIFIED | An uncertain provider request is not safe to replay after a crash with no response checkpoint. The system preserves the reservation and can close inconclusive. No external exactly-once guarantee is claimed. |
| Receiver failure and retry | VERIFIED | Durable outbox retry and signature tests run in the backend suite. A controlled HTTPS receiver verifies delivery and deduplication. |
| Live remote rate limit | VERIFIED | A pinned OpenRouter Google AI Studio request returned 429. The shared provider ledger persisted a cooldown and automatically prevented a second dispatch during it. |
| Fresh Compose start | BLOCKED | The isolated audit project stopped making progress at starting its database and Redis containers. A previous successful Docker report does not establish current startup. [Compose attempt](audit-evidence/final-compose-dependencies.txt) |
| Worker termination, Redis restart and complete multi-service fault drill | BLOCKED | A healthy complete isolated Compose stack is required for [verify_faults.ps1](../verify_faults.ps1). |

Run `docker compose -p behaviourlens-independent-audit up -d --wait` in an isolated environment, then `./verify_faults.ps1 -Project behaviourlens-independent-audit`. Use a disposable database for migration and retention exercises.

## Native PostgreSQL evidence

The checksum-verified PostgreSQL 17.12 Windows binary ran on an isolated loopback port. A fresh database reached revision 003. PostgreSQL denied cross-tenant reads and writes, scoped archived observations, and created one default suite under 12 concurrent first-read requests through the API. The 002-to-003 migration preserved a sentinel record. An actual `pg_dump` and `pg_restore` retained revision 003 and the sentinel, and the restored database passed RLS and concurrency checks again after restart. [Machine-readable results](audit-evidence/native-postgres-result.json) · [Audit harness](../audit/verify_native_postgres.ps1) · [PostgreSQL artifact source](https://www.enterprisedb.com/download-postgresql-binaries)
