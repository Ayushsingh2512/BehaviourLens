# Security architecture

The browser sends a project token. API role and project checks precede the tenant transaction. PostgreSQL uses policies on records, quota, batches and archives. RLS filters unscoped ORM queries and rejects incompatible project writes. The controller sets transaction-local role and tenant state. The internal worker still uses a privileged connection for cross-project scheduling and checkpointing. Isolation assumes the worker, application process and database owner are trusted. The app cannot protect against direct owner compromise.

Fernet protects credentials stored in secret columns for endpoints and alerts. The deployment operator owns key generation and distribution. Live secrets do not belong in screenshots, reports or repository configuration. Use managed key storage and planned rotation for production. Public outputs omit encrypted secrets as well as their plaintext.

Custom network endpoints must use approved HTTPS hosts. Resolution rejects non-public addresses, pins the chosen address for the outgoing connection, preserves hostname verification and disables redirects and proxy inheritance. The locally managed Ollama address is a trusted administrator configuration. Use network egress controls to limit the effect of a compromised service.

Webhook HMAC binds timestamp, event ID and raw body. Receivers must check expiration and deduplicate IDs. API workload admission is process-local. Project monetary and call limits are transactional reservations across workers, with only estimated pricing guarantees.

Live evaluation adds a separate proof-of-eligibility gate and application quota ledger before the production adapter. The provider account must enforce zero overage independently. See [provider compatibility](PROVIDER_COMPATIBILITY.md).

No external penetration test was performed. See [threat model](THREAT_MODEL.md), [provider validation](PROVIDER_VALIDATION.md), [database](DATABASE_DESIGN.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).
# Audit changes

Use the deployment operator credential for process-global `/metrics`. Project credentials continue to authorize scoped state, history and evidence. Campaign endpoints must be executed by the live runner, which resolves exact free variants and retains the account eligibility and quota gates. [Security evidence](SECURITY_AUDIT.md)
