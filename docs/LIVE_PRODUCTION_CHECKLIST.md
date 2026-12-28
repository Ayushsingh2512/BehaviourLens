# Live production verification

- Verify all six provider catalog and account boundaries before granting an inference attempt. A blocked entry is a legitimate result.
- Enqueue experimental work only from the CLI. The periodic scheduler ignores campaign run records, and the adapter refuses a campaign without its guarded context.
- Keep provider caps and quota ledger on trusted shared storage. Deployments with several distinct CLI hosts need a single coordinated quota store.
- Run the PostgreSQL tenant smoke on an isolated stack and verify access to hot and archived evidence.
- Exercise API, worker, broker and database liveness separately. The fault script must run against an isolated named Compose project.
- Exercise a controlled HTTPS receiver and verify that the app's production egress policy remains unchanged.
- Recheck account terms, offered load, queue delay, database locks, archive saturation, and actual provider churn before making availability claims.

See [outage verification command](../verify_faults.ps1), [provider compatibility](PROVIDER_COMPATIBILITY.md), and [live measurement report](LIVE_MODEL_VALIDATION.md).
