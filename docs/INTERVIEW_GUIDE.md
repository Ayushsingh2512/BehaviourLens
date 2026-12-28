# Technical interview guide

Answers describe repository behavior and distinguish tested guarantees from deployment assumptions. See [system design decisions](SYSTEM_DESIGN_DECISIONS.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

## Architecture and backend

### 1. What is the central invariant of BehaviourLens?

A confirmed incident needs measured, compatible screening evidence and an independently replicated material effect. A simulator label or free-form explanation cannot decide drift.

### 2. Why does one codebase run in three backend processes?

API, worker and Beat have different lifetimes and failure modes. They can be deployed separately while sharing models, transactions and detector code.

### 3. Is this service event-driven or database-driven?

The database owns schedules, jobs and delivery intent. Redis transports Celery work. Redis loss does not delete SQL intent.

### 4. Why is LangGraph not part of the frontend?

The graph handles expensive provider effects and durable recovery. The browser renders persisted run state and sends scoped commands.

### 5. Where is dependency injection used?

FastAPI Depends resolves authentication. Tenant transactions supply a scoped SQLAlchemy session. There is no general repository container.

### 6. Which routes are synchronous?

Most SQL-backed actions and reads use synchronous handlers. ASGI middleware applies rate and length checks. Offline job polling runs in a thread.

### 7. Why use REST rather than gRPC for the dashboard?

The browser can call HTTP directly, and endpoint history is simple to page. gRPC could be reconsidered for internal service boundaries.

### 8. How would a Flask rewrite affect correctness?

The workflows and SQL invariants could survive, but schemas, DI and OpenAPI need replacement. There is no measured framework bottleneck justifying it.

### 9. What runs without Redis?

SQLite mode polls from the API process and runs the same workflow. It is intended for local use with one process.

### 10. What is the hardest boundary to split?

Measurements and job leases share transactional invariants with the quota ledger. Splitting them needs contracts for reservations, idempotency and provenance.

## Databases, SQL and archives

### 11. Why does Record contain JSON?

Runs, suites, alerts and incidents carry evolving document shapes. Project, kind and timestamps remain indexed relational fields.

### 12. Which relationship is physically enforced in the archive?

The archive has a composite foreign key to the batch's run and phase. The batch-to-run relationship itself is logical.

### 13. How do cursor ties behave?

The API orders by creation time and ID, and uses both in its next-page predicate. A cursor lookup is scoped to the requesting project and kind.

### 14. Why use a transaction-local PostgreSQL role?

Connection pooling reuses connections. SET LOCAL keeps tenant-role state within the request transaction and policies constrain the query.

### 15. What happens if someone forgets a project WHERE clause?

The tenant role still sees only rows whose project matches the current scope. This does not protect a compromised database owner or worker.

### 16. Why does the worker bypass tenant role restrictions?

The worker claims due jobs across projects and persists checkpoints. It is part of the trusted control plane.

### 17. How does an archived observation still appear in the dashboard?

The evidence endpoint authorizes the run and decompresses an archive for an empty hot batch. The phase and response shape are unchanged.

### 18. Why keep baseline observations hot?

Screening and confirmation repeatedly read reference panels. The archive only moves completed monitoring observations.

### 19. Can the system delete old raw evidence yet?

No automatic raw-evidence deletion is applied. Audit and benchmark metadata have retention, and completed measurements are archived while remaining retrievable.

### 20. Can PostgreSQL read committed give a different result on a second read?

Yes. Run claims use conditional SQL and archived payload moves commit atomically. Code must not assume repeatable reads across separate statements.

## Queues, retries and LangGraph

### 21. What does Celery Beat actually schedule?

It schedules periodic sweeps. SQL endpoint due times determine which monitoring runs to enqueue.

### 22. What keeps two workers from claiming a run?

A conditional SQL update on the lease claims it. Heartbeats extend live work, while expired leases become eligible again.

### 23. What does the graph store in SQL apart from LangGraph checkpoints?

Observations, reservations, run reports, incidents and alerts. Those facts are separate from the graph's control-state checkpoint.

### 24. Why might a retry stop after finding an empty batch?

An upstream call may have been billed. Retrying could double charge. The reservation records an ambiguous side effect.

### 25. What is the exactly-once claim here?

There is no end-to-end exactly-once claim. Completed logical phases and incidents are idempotent, and upstream requests or webhooks can have uncertain delivery.

### 26. Why would RQ be viable?

The SQL state machine and idempotency are the important invariants. RQ can transport work, but scheduler and reliability integrations would require replacement.

### 27. What does an interrupted confirmation resume from?

A graph checkpoint identifies the next node. If the phase committed observations before interruption, the worker reuses the recorded batch.

### 28. Do failed notifications block incident creation?

No. The incident and report exist before dispatch. Delivery runs from a durable outbox with its own attempts and lease.

### 29. Can an expired webhook attempt be delivered twice?

Yes, if the old attempt succeeded just before it died. Receivers must deduplicate using the signed stable event ID.

### 30. How would you design a dead-letter workflow?

Persist failure reason and state, add reviewed redrive controls, and never replay a billable reservation without checking upstream idempotency. Current behavior uses bounded terminal failure.

## Statistics and validation

### 31. What is a sample in the deployed comparator?

One complete interleaved request block for a family contributes one behavior score and one robust latency summary.

### 32. Why avoid pooling individual provider calls as independent?

Calls may share time, prompt or cache effects. Treating them as independent overstates effective sample size.

### 33. Does aggregation solve long-range dependence?

No. Correlations spanning blocks or baseline and monitoring periods can still invalidate the nominal intervals and error rates.

### 34. What is the hypothesis for behavior?

The comparison tests a mean change in family block scores. A signal must also cross a material absolute effect floor.

### 35. Why Welch rather than pooled-variance t?

The baseline and current conditions can have different variability. Welch permits unequal variances, though inference is still approximate.

### 36. Where are Fisher and KS used?

They are available in the legacy detector and quick offline comparison, not in the main block-based production decision rule.

### 37. When would Fisher be appropriate?

For sparse independent binary outcome counts under a contingency-table model. It is not a substitute for handling blocks or repeated hypotheses.

### 38. What would a Wasserstein distance detect?

Differences in empirical distributions on the feature's units. It would need calibrated null inference and interpretation before adoption.

### 39. Why are there two baseline panels?

Candidate selection uses one. The second is reserved for verification, reducing the risk that a noisy reference observation drives both.

### 40. Why can't you multiply the two p-values?

The rounds share conditions and selection. Even separate panels do not imply complete independence of latent provider behavior.

### 41. How is repeated monitoring controlled?

A predeclared maximum of twenty screens divides the screen error allowance. Bonferroni accounts for the family-by-metric tests at each comparison.

### 42. Does the look bound control the probability of any incident forever?

No. It applies per reference under calibrated marginal p-values. Re-baselining, dependence, and repeated customer tuning change the interpretation.

### 43. Why does the UI show two intervals?

The 95% marginal interval describes one effect. The decision interval uses the adjusted threshold for the declared family of tests.

### 44. Could BH replace Bonferroni?

It controls a different error objective. It can improve discovery power, but the product cares about any repeated false incident per reference, not just average false discovery proportion.

### 45. Why does absence of detected drift sometimes yield inconclusive?

The block count and confidence bounds may not rule out the predefined substantial effect. Lack of significance alone is weak evidence for stability.

### 46. Why is the production default fixed sizing?

In earlier validation fixed sizing and adaptive confirmation tied on accuracy. Fixed sizing used about 12.6% fewer calls in the primary validation cohort.

### 47. How can the larger profile improve subtle detection?

More independent block evidence narrows estimates, and a lower materiality floor allows smaller candidate effects. Both changes increase cost or sensitivity to null-model error.

### 48. How does the detector distinguish latency problems?

Latency-only corroboration and severe upstream failure become operational degradation. Behavioral decisions use the separate validator-based feature.

### 49. Are gradual and abrupt labels calibrated detectors?

They summarize recent family history after a confirmed level change. They do not create a second alert and their label accuracy is not established.

### 50. When would CUSUM, EWMA or a change-point model be better?

They can detect small persistent changes sooner with stable residuals and calibrated control limits. They need new evaluation across nonstationary and correlated scenarios.

## LLM assessment and evaluation

### 51. What is preserved when a model returns unexpected output?

Validator scores, timing, token use and error categories. The provider's full response body is not the incident trigger.

### 52. Why combine deterministic and semantic signals?

Strict task requirements need exact checks, while paraphrases can vary. Continuous similarity can add evidence without making embeddings the sole definition of correctness.

### 53. What is the limitation of MiniLM for contradictions?

Similar wording can be close in embedding space even if the meaning reverses. A similarity threshold alone is insufficient.

### 54. Why add explicit lexical conflict guards?

Mismatched values, days and selected opposing verbs signal obvious contradictions in short answers. They reduce some false passes without a judge request.

### 55. Can a lexical guard wrongly reject a good paraphrase?

Yes. Scope, quoted text and multi-fact answers can produce mismatched tokens that are not actual contradictions. Validate within the intended probe domain.

### 56. What would an external LLM judge add?

It can evaluate nuanced rubrics but introduces cost, model drift, prompt injection exposure and disagreement. It would need independent human-labeled calibration.

### 57. Why use a simulator when live behavior is stochastic?

It provides known interventions, controlled seeds and repeatable failure modes. It cannot establish live-account compatibility or real-world prevalence.

### 58. How do you keep the held-out method untouched?

Freeze the selected method and source digest from validation before the test split is viewed. Publish test rows and reserve new seeds and scenario assumptions for future tuning.

### 59. Why report primary and all-shift results?

Substantial shifts were a predefined deployment target, but narrower success can hide subtle misses. Both cohorts help communicate what remains undetected.

### 60. What does zero false positives prove?

Only zero observed under the evaluated controls. The finite-sample interval and dependence assumptions limit the inference.

## Security and operations

### 61. What prevents requests to private network targets?

Allowed custom hostnames, public IP resolution, pinned destinations, TLS checks and disallowed redirects. Controlled egress remains important.

### 62. How does replay checking work in a webhook receiver?

Verify HMAC on the exact bytes with the timestamp and event ID, check freshness, then atomically deduplicate the ID for the retry horizon.

### 63. Where do keys live?

A deployment provides encryption and project credentials through environment or managed secret injection. Encrypted provider and webhook data live in SQL records.

### 64. Why prefer managed identity for an internet deployment?

Static bearer tokens are simple but have coarse rotation. Managed identity can add expiry, revocation and strong operator audit.

### 65. Does a daily reservation guarantee a dollar ceiling?

No. The app reserves conservative estimated costs based on configured pricing and caps. Provider fees and unreported usage can differ.

### 66. How are concurrent quotas enforced?

The daily project ledger uses a conditional insert or update. A denied transaction cannot reserve the batch and dispatch calls.

### 67. What is the rate limiter algorithm?

A fixed window counts per client host in one API process. It can burst at the boundary, and each replica maintains its own count.

### 68. Why distinguish readiness and health?

A living process can be unable to use SQL or Redis. Readiness determines whether it can serve its normal traffic, while health reflects process availability.

### 69. If Redis fails, what data loss should you expect?

The broker may lose pending messages, but persisted schedules and run leases remain. The sweeper can dispatch them again once available.

### 70. What must be backed up for investigation recovery?

Application tables including archives, provider keys under managed protection, and LangGraph checkpoint state. Coordinated restore matters.

## Frontend, scalability and verification

### 71. Why use browser polling instead of WebSockets?

Progress is low-frequency, the command path already exists via HTTP, and polling is simple to deploy. SSE can reduce repeated idle reads.

### 72. How does the table distinguish old evidence from current evidence?

The report identifies the block-based policy. The dashboard uses adjusted-p labeling and shows block counts for current evidence while preserving the legacy format.

### 73. Why don't you run all UI data through SSR?

A static shell is easy to deploy and the browser already holds the token for API polling. Tokenized SSR would require a different session and caching model.

### 74. What is the first scaling metric to measure for workers?

Queue age split from provider duration. HTTP p95 alone cannot tell whether monitoring work is waiting to start.

### 75. What does a local HTTP load test omit?

Live API quotas, multi-host latency, provider backpressure and prolonged operational resource pressure. Overload responses and successful throughput should be reported separately.

### 76. Why does Compose still matter if production is managed?

Reproducible isolated verification can run migrations, PostgreSQL, Redis, the graph and dashboard without managed credentials.

### 77. Why test PostgreSQL when SQLite tests pass?

RLS, row locks, checkpoint behavior and SQL dialect differences cannot be established by SQLite.

### 78. How do you validate drift end to end?

Create a stable baseline, schedule a check, introduce a simulator intervention, confirm the same-direction effect and inspect persisted incident evidence.

### 79. Which tests establish recovery guarantees?

Checkpoint interruption and bounded exhaustion exercise precise failure paths. Container and database failure tests are needed for broader resilience.

### 80. What must happen before claiming production readiness?

Validate authorized providers, sustained and failure-prone load, backups and restores, operational identity boundaries, audited dependencies and environment-specific telemetry.

### 81. How is a model qualified for a zero-spend live experiment?

Check the exact model in the provider catalog and verify the account’s free coverage and overage controls. Reserve request and token capacity before dispatch. A verified catalog entry alone cannot authorize a call. For local Ollama, bind the campaign fingerprint to the installed model digest. See [provider compatibility](PROVIDER_COMPATIBILITY.md).

### 82. What does a controlled live intervention validate?

It tests the production investigation graph against real responses and a known experimental change. The offline evaluator owns the labels and records where the harness injected a failure or altered a response. Use independent reference and confirmation panels and select the profile on validation before opening the held-out split. See [live methodology](LIVE_EXPERIMENT_METHODOLOGY.md).

# Audit follow-up questions

**Why can a nominally significant subtle effect remain inconclusive?** The 25-point Qwen3 change had raw p = 0.015 but corrected p = 0.030 exceeded the 0.0025 sequential threshold. Use prespecified power calculations, count independent blocks, and preserve inconclusive results. [Statistical audit](STATISTICAL_CORRECTNESS_AUDIT.md)

**What prevents a free OpenRouter experiment from using the paid variant?** Exact variant lookup, a provider pin, fallback disabled, zero-price constraints, quota reservations, and operator-confirmed account coverage form separate checks. The audit observed a qualifying route reject dispatch with 429 and confirmed a different exact free route at $0. [Live evidence](LIVE_MODEL_VALIDATION.md)
