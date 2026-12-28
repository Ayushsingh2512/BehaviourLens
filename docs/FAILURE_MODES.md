# Failure modes

| Failure | Detection | Current outcome | What to inspect |
| --- | --- | --- | --- |
| Worker dies after checkpoint | SQL lease expires | Redis redelivery or sweep, then graph resumes | Run lease, persisted phase, graph thread |
| Worker dies after dispatch | Reserved phase is empty | Bounded retry and inconclusive, no paid dispatch replay | Ledger and provider usage |
| Broker is unavailable | Readiness Redis ping or broker errors | SQL intent remains and periodic scheduling recovers when connected | Redis reachability and oldest due run |
| Database is unavailable | Health still responds while readiness fails | Database-backed operations fail. Transactions roll back | PostgreSQL connection and migration state |
| Provider rate limits | Adapter returns upstream failure | Circuit breaker slows repeated calls. Excess family failures are operational | Account quota and process gate |
| Baseline incompatible | Configuration fingerprint comparison | CONFIG_CHANGED without spending on new probes | Provider, suite, calibration and encoder revision |
| Long dependence or scarce observations | Wide decision intervals or too few complete blocks | INCONCLUSIVE | Complete-block counts and matched references |
| Notification timeout or 5xx | Signed delivery attempt error | Exponential retry with stable event identity | Outbox due time and receiver deduplication |
| Archive interruption | Transaction rollback | Original or archived payload remains readable | Composite batch key and archive record |
| Quota exhausted | Conditional reservation denied | No new provider dispatch. Run can be inconclusive | Daily project ledger and estimated usage |

A live quota or route interruption becomes inconclusive. The CLI retains the failed attempt and ledger reservation, and checks persisted cooldown before attempting another window. It does not reroute to a paid model or reuse an ambiguous dispatch.

A reserved but empty batch differs from an archived one. Archival only handles completed monitor runs and preserves an archive record. Do not replay retired work by clearing reservations. See [operations](OPERATIONS.md) and [security](SECURITY_ARCHITECTURE.md).
