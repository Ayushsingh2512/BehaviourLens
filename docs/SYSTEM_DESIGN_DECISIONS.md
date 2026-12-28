# System design decisions

This decision book describes the deployed repository configuration and its limits. Statistical measurements are reported separately from theoretical architecture comparisons. Implementation paths are relative to the repository root. Follow-up interview answers are in [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md).

## Live validation addendum

The campaign runner uses the production graph and provider adapters with a scoped transport bridge. A separate detector would make results difficult to interpret. A remote proxy service would enable remote workers, but would add secrets, routing policy and a source of skew. The in-process bridge keeps the same measurement contracts and lets the ledger authorize each attempt. The trade-off is that campaign runs require an explicit runner and one designated ledger. Account-level enforced no-overage remains outside the process. See [live methodology](LIVE_EXPERIMENT_METHODOLOGY.md) for implemented controls and tests.

## 01 · Deployment boundaries

**Problem.** Probe calls and confirmations can outlive a request.

**Requirements.** Keep one deployable codebase and scale provider work independently.

**Implemented.** FastAPI, Celery worker, and Beat run as separately managed processes from one Python image.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Microservices isolate releases and failures but add network contracts and on-call overhead.
- Serverless jobs remove idle servers but impose time limits and complicate long leases.

**Selection and trade-off.** Shared modules keep local and distributed modes behaviorally aligned. Release boundaries remain coupled.

**Reconsider when.** Split provider execution if sustained load demands different queue priorities or isolation.

**Implementation.** `compose.yaml`, `api.py`, `jobs.py`, `workflow.py`.

**Evidence.** PostgreSQL scheduled smoke tests traverse API, worker, checkpoint and incident storage. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for deployment boundaries?

**Answer.** Split provider execution if sustained load demands different queue priorities or isolation. Shared modules keep local and distributed modes behaviorally aligned. Release boundaries remain coupled.

## 02 · Capacity strategy

**Problem.** Upstream calls, statistical comparisons and database scans have different bottlenecks.

**Requirements.** Separate workload capacity from provider and project budgets.

**Implemented.** Compose starts two Celery child processes. A database lease allows competing workers without duplicating a completed run.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Scale-up minimizes operational complexity but hits single-host and provider limits.
- Horizontal workers add capacity but increase queue traffic, database connections and global rate contention.

**Selection and trade-off.** The current topology is cheap to run locally. Global call reservations do not coordinate per-provider requests per second.

**Reconsider when.** Increase processes only after measuring remaining lease duration, API latency and broker age.

**Implementation.** `compose.yaml`, `jobs.py`, `operations.py`, `providers.py`.

**Evidence.** The local load runs cover ingress and rate limiting. They do not establish worker scaling. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for capacity strategy?

**Answer.** Increase processes only after measuring remaining lease duration, API latency and broker age. The current topology is cheap to run locally. Global call reservations do not coordinate per-provider requests per second.

## 03 · HTTP framework and concurrency

**Problem.** Expose typed control-plane operations while leaving provider calls off request threads.

**Requirements.** Validate inputs, authenticate project scope and preserve a simple synchronous SQL lifecycle.

**Implemented.** FastAPI uses Pydantic models and synchronous handlers. ASGI middleware handles admission, and the offline scheduler uses a thread.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Django provides a mature admin and ORM but introduces a second application stack for this small control plane.
- Flask is smaller but requires wiring validation and API schemas.

**Selection and trade-off.** FastAPI fit the schema-first API. Blocking database work still consumes thread pool capacity.

**Reconsider when.** Move high-volume read routes to an async database stack only after thread-pool saturation is measured.

**Implementation.** `api.py`, `db.py`, `jobs.py`.

**Evidence.** Pytest and the browser exercise the same request handlers. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for http framework and concurrency?

**Answer.** Move high-volume read routes to an async database stack only after thread-pool saturation is measured. FastAPI fit the schema-first API. Blocking database work still consumes thread pool capacity.

## 04 · API contract and dependency management

**Problem.** Separate the browser contract from persistence without losing transactional context.

**Requirements.** Keep one scope per request and stable pagination for history.

**Implemented.** REST commands and project-scoped reads use FastAPI Depends for auth and a tenant transaction. ORM calls remain in modules or handlers.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- GraphQL can batch selections but adds resolver-level policy and complexity.
- gRPC is efficient for internal service calls but needs browser translation. A repository interface would help with multiple storage engines but hides query details today.

**Selection and trade-off.** HTTP and explicit SQLAlchemy sessions are easy to reproduce. The command endpoint is operation-oriented and not fully resource-oriented.

**Reconsider when.** Add typed repositories if query duplication makes policy enforcement unreliable. Adopt RPC after a service split.

**Implementation.** `api.py`, `db.py`, `web/app/page.tsx`.

**Evidence.** Project tests cover authorization and the cursor from a different project. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for api contract and dependency management?

**Answer.** Add typed repositories if query duplication makes policy enforcement unreliable. Adopt RPC after a service split. HTTP and explicit SQLAlchemy sessions are easy to reproduce. The command endpoint is operation-oriented and not fully resource-oriented.

## 05 · Database engine

**Problem.** Persist run state, leases, quota accounting and graph checkpoints.

**Requirements.** Support transactions, restarts and a cheap local test path.

**Implemented.** PostgreSQL backs Compose. SQLite supports offline single-process operation and most tests.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- MongoDB supports document evolution but would change checkpoint integration and lease/query semantics.
- SQLite alone is simple but serializes writers and offers no PostgreSQL row policies.

**Selection and trade-off.** PostgreSQL provides the concurrency and policy mechanisms needed by a shared service. It increases setup and operational burden.

**Reconsider when.** Keep SQLite for development. Reconsider another store only if observed workloads require distinct access patterns.

**Implementation.** `db.py`, `compose.yaml`, `migrations`, `workflow.py`.

**Evidence.** Alembic integration and real scheduled smoke complement SQLite tests. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for database engine?

**Answer.** Keep SQLite for development. Reconsider another store only if observed workloads require distinct access patterns. PostgreSQL provides the concurrency and policy mechanisms needed by a shared service. It increases setup and operational burden.

## 06 · Physical schema and ORM

**Problem.** Store changing evidence formats without committing every field to a migration.

**Requirements.** Support project-kind filters and atomic mutations with stable identities.

**Implemented.** SQLAlchemy maps indexed records, composite observation batches, and a daily quota table. Record payloads are JSON.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Fully normalized run, suite and incident tables enforce relationships more strongly at the cost of more migrations.
- Raw SQL maximizes query control but spreads serialization and dialect handling across features.

**Selection and trade-off.** The hybrid schema was economical for the prototype. JSON joins and integrity checks are less enforceable than foreign keys.

**Reconsider when.** Normalize run identity, suite membership and foreign keys when retention or analytics scans become expensive.

**Implementation.** `db.py`, `migrations/versions/001.py`, `migrations/versions/002.py`, `api.py`.

**Evidence.** History cursor tests and the quota race test cover core paths. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for physical schema and orm?

**Answer.** Normalize run identity, suite membership and foreign keys when retention or analytics scans become expensive. The hybrid schema was economical for the prototype. JSON joins and integrity checks are less enforceable than foreign keys.

## 07 · Concurrency control

**Problem.** Overlapping API requests, retries and dispatch ticks can claim the same work.

**Requirements.** Make leasing and billing reservations atomic without serializing independent projects.

**Implemented.** Conditional updates claim run leases, row locks serialize reference look assignment in PostgreSQL, and quota uses a conditional upsert.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Serializable transactions prevent more anomalies but require retry discipline.
- Advisory locks are cheap but are invisible to non-cooperating writers and require deliberate session handling.

**Selection and trade-off.** Local row and predicate locking avoids a global critical section. External inference is outside a database transaction.

**Reconsider when.** Use stronger constraints or serializable retry if new operations span several mutable records and assumptions break.

**Implementation.** `workflow.py`, `jobs.py`, `operations.py`.

**Evidence.** Lease recovery and concurrent quota reservation tests cover duplicate work and budget boundaries. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for concurrency control?

**Answer.** Use stronger constraints or serializable retry if new operations span several mutable records and assumptions break. Local row and predicate locking avoids a global critical section. External inference is outside a database transaction.

## 08 · Evidence storage and archival

**Problem.** Large observation payloads compete with current runs for storage and reads.

**Requirements.** Keep run evidence inspectable and keep active references available.

**Implemented.** A worker moves old completed monitoring batches into a composite-key gzip archive. Run details transparently read either representation.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Aggregate-only storage is cheap but prevents reproducibility and incident inspection.
- Object storage scales independently but requires durable pointers, credentials and consistency checks.

**Selection and trade-off.** Database archival preserves transactional visibility. Compression still consumes worker CPU and cold storage remains in PostgreSQL.

**Reconsider when.** Move archives to versioned object storage once database backups or cold volume dominate. Establish legal retention before deleting evidence.

**Implementation.** `archival.py`, `db.py`, `api.py`, `migrations/versions/003.py`.

**Evidence.** Archive tests check replay safety, recoverability and that baselines stay hot. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for evidence storage and archival?

**Answer.** Move archives to versioned object storage once database backups or cold volume dominate. Establish legal retention before deleting evidence. Database archival preserves transactional visibility. Compression still consumes worker CPU and cold storage remains in PostgreSQL.

## 09 · Tenant security and checkpoints

**Problem.** One authenticated project must not retrieve another project's runs or batches.

**Requirements.** Preserve internal scheduler access while limiting HTTP database transactions.

**Implemented.** PostgreSQL uses a transaction-local tenant role and project setting for API policies. Worker checkpoints stay in private tables.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Separate databases per tenant yield stronger blast-radius isolation with higher provisioning and operational cost.
- Application-only scoping runs on SQLite but a missed predicate exposes data.

**Selection and trade-off.** RLS protects against query predicate omissions. The trusted connection and worker role can access all projects, so process compromise is outside this boundary.

**Reconsider when.** Use distinct logins per process or separate databases when deployment requires stronger trust separation.

**Implementation.** `db.py`, `api.py`, `migrations/versions/003.py`, `smoke_rls.py`.

**Evidence.** Real PostgreSQL smoke checks unfiltered reads, cross-tenant write rejection and archived evidence visibility. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for tenant security and checkpoints?

**Answer.** Use distinct logins per process or separate databases when deployment requires stronger trust separation. RLS protects against query predicate omissions. The trusted connection and worker role can access all projects, so process compromise is outside this boundary.

## 10 · Queue and scheduler

**Problem.** Scheduled work should survive outside API processes.

**Requirements.** Dispatch due runs and notifications with at-least-once delivery.

**Implemented.** Celery runs jobs, Redis brokers them, and one Beat instance periodically triggers a database sweep.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- RQ or Dramatiq can simplify worker configuration but need equivalent scheduling and recovery controls.
- RabbitMQ offers explicit acknowledgements and routing. Kafka offers replay but is excessive for polling a database queue.

**Selection and trade-off.** Redis and Beat have low setup cost. Redis is not the permanent source of run truth and each scheduler tick scans persisted work.

**Reconsider when.** Use an external trigger for managed deployments, or RabbitMQ if routing and delivery semantics justify it.

**Implementation.** `jobs.py`, `compose.yaml`.

**Evidence.** Scheduled Compose smoke, SQLite scheduler test and run lease recovery test. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for queue and scheduler?

**Answer.** Use an external trigger for managed deployments, or RabbitMQ if routing and delivery semantics justify it. Redis and Beat have low setup cost. Redis is not the permanent source of run truth and each scheduler tick scans persisted work.

## 11 · Scheduling alternatives

**Problem.** Schedules need a single authority across replicas.

**Requirements.** Avoid in-worker timers and keep due times durable.

**Implemented.** Beat triggers scans while SQL stores endpoint due times and run leases.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- APScheduler would be convenient in one service but needs a coordinating job store across replicas.
- Managed cron removes a persistent Beat process but requires an authenticated trigger and provider availability.

**Selection and trade-off.** One Beat is straightforward. Timing is coarse and downtime can skip intermediate intervals.

**Reconsider when.** Use external scheduling when one-host failure recovery requires a platform-managed trigger.

**Implementation.** `jobs.py`, `compose.yaml`.

**Evidence.** Scheduling tests force a due time and verify one run is processed. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for scheduling alternatives?

**Answer.** Use external scheduling when one-host failure recovery requires a platform-managed trigger. One Beat is straightforward. Timing is coarse and downtime can skip intermediate intervals.

## 12 · Failure semantics and idempotency

**Problem.** A worker can die after an upstream request but before persistence.

**Requirements.** Avoid charging twice when delivery is ambiguous.

**Implemented.** An empty reserved batch makes the graph fail closed. Committed observations are reused. Exhausted attempts create an inconclusive outcome.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Blind retries improve completion but may double charge upstream.
- An upstream idempotency key would reduce ambiguity but is not supported uniformly. A dead-letter queue helps operations with replay controls.

**Selection and trade-off.** The system deliberately trades completion for spend integrity. Failures are bounded but there is no dedicated dead-letter service.

**Reconsider when.** Add provider-specific idempotency and a reviewed redrive path when supported.

**Implementation.** `workflow.py`, `jobs.py`, `db.py`.

**Evidence.** Checkpoint resume and exhausted-budget tests inspect persisted batches and repeat behavior. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for failure semantics and idempotency?

**Answer.** Add provider-specific idempotency and a reviewed redrive path when supported. The system deliberately trades completion for spend integrity. Failures are bounded but there is no dedicated dead-letter service.

## 13 · Investigation orchestration

**Problem.** An investigation needs branching, recovery and auditable state.

**Requirements.** Resume with the same evidence after interruption.

**Implemented.** LangGraph coordinates task nodes with PostgreSQL checkpoints or SQLite development checkpoints.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- A LangChain chain is simple for linear prompting but does not provide equivalent workflow branching and durability by itself.
- A custom persisted state machine offers tighter control but requires schema, transition and replay maintenance.

**Selection and trade-off.** LangGraph makes branches explicit with a framework dependency. Evidence and control state still have distinct transaction boundaries.

**Reconsider when.** Switch to a custom state machine when compliance or throughput needs require tighter transaction coupling.

**Implementation.** `workflow.py`, `db.py`.

**Evidence.** Checkpoint interruption tests prove a saved batch is not replayed. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for investigation orchestration?

**Answer.** Switch to a custom state machine when compliance or throughput needs require tighter transaction coupling. LangGraph makes branches explicit with a framework dependency. Evidence and control state still have distinct transaction boundaries.

## 14 · Decision authority

**Problem.** An operator must be able to explain why a drift incident exists.

**Requirements.** Reproduce classification without a model making the decision.

**Implemented.** A deterministic graph checks data, quota, confirmation and effect direction. A report summarizes stored evidence.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- An autonomous agent may adapt to new anomalies but is hard to validate and may spend unpredictably.
- Unconditional second measurements simplify orchestration but pay for quiet windows.

**Selection and trade-off.** Conditional follow-up saves calls on quiet runs and narrows scope. Candidate selection must be independent of confirmation sampling.

**Reconsider when.** Use a judge only on an explicitly separate labeled task after calibration, and keep its output advisory.

**Implementation.** `workflow.py`, `reliability.py`, `probes.py`.

**Evidence.** Same-family directional confirmation and insufficient-budget paths are tested. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for decision authority?

**Answer.** Use a judge only on an explicitly separate labeled task after calibration, and keep its output advisory. Conditional follow-up saves calls on quiet runs and narrows scope. Candidate selection must be independent of confirmation sampling.

## 15 · Behavioral features

**Problem.** Exact text is too brittle for varied but equivalent answers.

**Requirements.** Detect validator changes while preserving inspectable signals.

**Implemented.** Deterministic validators and a bounded hybrid family score are compared separately from median log latency. Optional embeddings supply continuous similarity.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Exact response matching is cheap and useful for structured output but penalizes paraphrases.
- Embedding-only monitoring is flexible but can hide arithmetic, negation and refusal changes.

**Selection and trade-off.** Hybrid signals preserve task correctness and variation. Aggregating by family can dilute a single broken probe.

**Reconsider when.** Add probe-specific hypotheses with an explicit multiplicity budget when single-probe regressions are important.

**Implementation.** `probes.py`, `reliability.py`, `detector.py`.

**Evidence.** Core simulator tests and labeled MiniLM checks document intended and failed cases. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for behavioral features?

**Answer.** Add probe-specific hypotheses with an explicit multiplicity budget when single-probe regressions are important. Hybrid signals preserve task correctness and variation. Aggregating by family can dilute a single broken probe.

## 16 · Binary and distribution tests

**Problem.** Outcome rates and latency distributions have different measurement properties.

**Requirements.** Publish interpretable effects with realistic dependence assumptions.

**Implemented.** Production uses Welch comparisons on complete block scores and medians. Legacy detector includes Fisher and KS as comparators.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Fisher tests sparse tables exactly under independent counts. Chi-square is faster for large counts but approximates sparse tables poorly.
- KS captures shape changes, Wasserstein expresses transport distance, and block permutation gives an empirical null if exchangeability holds.

**Selection and trade-off.** Block summaries limit pseudoreplication but discard some distribution information. Welch and its confidence intervals are approximate.

**Reconsider when.** Use calibrated block permutation or distribution distances when correlations or tail changes dominate.

**Implementation.** `reliability.py`, `detector.py`, `validate.py`.

**Evidence.** Correlated, heavy-tailed, missing and latency episodes expose behavior under these assumptions. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for binary and distribution tests?

**Answer.** Use calibrated block permutation or distribution distances when correlations or tail changes dominate. Block summaries limit pseudoreplication but discard some distribution information. Welch and its confidence intervals are approximate.

## 17 · Multiplicity and shared references

**Problem.** Repeated comparisons create excess false alarms and correlated screening and confirmation errors.

**Requirements.** Control per-reference looks and require independently reproducible evidence.

**Implemented.** Bonferroni allocates across families and the first 20 screens. A second reference batch and fresh observations confirm the candidate. No p-values are multiplied.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- BH can yield more discoveries but targets discovery proportion and requires dependence assumptions for common guarantees.
- Holm is uniformly no worse than simple Bonferroni in a fixed family. Always-valid evidence can allow flexible timing after custom calibration.

**Selection and trade-off.** A simple union bound handles dependent looks if marginal tests are calibrated. It is conservative and does not cover recursive re-baselining.

**Reconsider when.** Use a prespecified sequential design with empirically checked error under long-memory dependence.

**Implementation.** `reliability.py`, `workflow.py`, `docs/STATISTICAL_VALIDATION.md`.

**Evidence.** The original held-out primary cohort had 0 alarms in 480 negatives. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for multiplicity and shared references?

**Answer.** Use a prespecified sequential design with empirically checked error under long-memory dependence. A simple union bound handles dependent looks if marginal tests are calibrated. It is conservative and does not cover recursive re-baselining.

## 18 · Sizing and detector selection

**Problem.** Low variance scenarios benefit little from collecting additional probes, while subtle drift needs more information.

**Requirements.** Respect minimum effects and call caps without optimizing against the test split.

**Implemented.** Fixed sizing is deployed. Adaptive planning is opt-in. A higher-information sensitive profile is separately evaluated under the same sequential safeguards.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Variance-based adaptive sizing can spend on uncertain categories but can be limited by reference size.
- Boundary-spending or group-sequential evidence can reduce delay but requires a fresh design and validation for correlated blocks.

**Selection and trade-off.** The original fixed profile matched validation F1 using 12.6% fewer calls. The larger profile may improve sensitivity at a substantially higher cost.

**Reconsider when.** Promote a profile only if fresh-validation performance and realistic provider budgets justify the trade.

**Implementation.** `reliability.py`, `workflow.py`, `validate_sensitive.py`.

**Evidence.** Both reports publish episode counts, decisions, cost and delay. The original design missed all subtle test episodes. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for sizing and detector selection?

**Answer.** Promote a profile only if fresh-validation performance and realistic provider budgets justify the trade. The original fixed profile matched validation F1 using 12.6% fewer calls. The larger profile may improve sensitivity at a substantially higher cost.

## 19 · Baseline and drift shape

**Problem.** A slow decline can be absorbed by a self-updating reference.

**Requirements.** Control what a reference means and distinguish level changes from shape labels.

**Implemented.** Two immutable reference panels anchor an endpoint and suite hash. Trend labels summarize recent confirmed family history.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Rolling baselines adapt to benign upgrades but can normalize gradual degradation.
- EWMA, CUSUM or probabilistic change points specialize in gradual shifts or abrupt breaks but need calibrated control limits and stable residual models.

**Selection and trade-off.** Static references preserve comparability but expire after the declared look budget. Shape labels are descriptive.

**Reconsider when.** Use a separately audited rolling reference or calibrated time-series detector where known seasonal behavior dominates.

**Implementation.** `workflow.py`, `detector.py`, `reliability.py`.

**Evidence.** Gradual-shift detection is measured. Gradual-versus-abrupt label accuracy is not established. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for baseline and drift shape?

**Answer.** Use a separately audited rolling reference or calibrated time-series detector where known seasonal behavior dominates. Static references preserve comparability but expire after the declared look budget. Shape labels are descriptive.

## 20 · Semantic model choice

**Problem.** Similar sentences can have opposite meaning and embeddings can overweight shared vocabulary.

**Requirements.** Provide a local semantic feature with deterministic safeguards.

**Implemented.** Lexical overlap is the zero-dependency default. Local MiniLM is optional and can be combined with explicit contradiction checks.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- A larger embedding model can improve paraphrase ranking but costs more CPU and memory and still misses some contradictions.
- An NLI cross-encoder or rubric-based LLM judge can reason about entailment but adds cost, model risk and calibration burden.

**Selection and trade-off.** MiniLM is inexpensive to run locally. The original 12-pair test scored 6 correct and is insufficient for promotion.

**Reconsider when.** Use domain-labeled entailment cases and a held-out comparison before changing defaults.

**Implementation.** `probes.py`, `validate_semantics.py`, `docs/validation/semantic.json`.

**Evidence.** Labeled pair outputs expose false passes on contradictions and false rejects on paraphrases. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for semantic model choice?

**Answer.** Use domain-labeled entailment cases and a held-out comparison before changing defaults. MiniLM is inexpensive to run locally. The original 12-pair test scored 6 correct and is insufficient for promotion.

## 21 · Evaluation split and interval design

**Problem.** Threshold tuning on the final seeds creates optimistic reported accuracy.

**Requirements.** Distinguish method choice from performance reporting.

**Implemented.** Disjoint deterministic splits and pre-test manifests freeze selection. Wilson intervals cover episode rates and bootstrap intervals cover F1 and trade-offs.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Paired resamples across scenarios make method differences easier to compare but need prespecified aggregation weights.
- A live shadow study yields stronger external validity but needs credentials, cost and trustworthy incident labels.

**Selection and trade-off.** Simulation is reproducible and cheap. Scenario prevalence and correlation assumptions constrain interpretation.

**Reconsider when.** Collect natural drift and authorized shadow measurements before operational guarantees.

**Implementation.** `validate.py`, `validate_sensitive.py`, `summarize_tradeoffs.py`.

**Evidence.** Original bundle contains 1,500 unique seeds across three splits and frozen source bytes. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for evaluation split and interval design?

**Answer.** Collect natural drift and authorized shadow measurements before operational guarantees. Simulation is reproducible and cheap. Scenario prevalence and correlation assumptions constrain interpretation.

## 22 · Admission and provider backoff

**Problem.** One client or a flaky upstream can consume shared resources.

**Requirements.** Bound burst work and recover from intermittent upstream errors.

**Implemented.** The API uses a local fixed-window IP counter. Provider gates rate-limit and circuit-break per worker process. SQL quotas bound project reservations across processes.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Token buckets permit controlled bursts and can be centralized in Redis.
- Leaky buckets smooth throughput, while sliding windows avoid boundary bursts at greater state cost. Retry-only can amplify an outage.

**Selection and trade-off.** The existing design is simple and auditable but per-process admission thresholds multiply across replicas.

**Reconsider when.** Use distributed ingress and per-provider token buckets whenever replicas or shared client networks change fairness needs.

**Implementation.** `api.py`, `providers.py`, `operations.py`.

**Evidence.** The 90-second overload run produced 429s without recorded transport failures. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for admission and provider backoff?

**Answer.** Use distributed ingress and per-provider token buckets whenever replicas or shared client networks change fairness needs. The existing design is simple and auditable but per-process admission thresholds multiply across replicas.

## 23 · Notifications

**Problem.** Incidents must survive destination failure and attempted replay.

**Requirements.** Retry without blocking the graph and preserve event identity.

**Implemented.** A leased SQL outbox signs event ID, timestamp and body using HMAC. Retries back off and retain the same idempotency key.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Direct webhook calls are simple but couple report completion to downstream availability.
- An event-bus relay enables multiple sinks but introduces more durable infrastructure.

**Selection and trade-off.** Outbox operation is at least once. The receiver must enforce freshness and atomically deduplicate event IDs.

**Reconsider when.** Introduce an external relay or reviewed redrive for independent delivery SLAs.

**Implementation.** `operations.py`, `workflow.py`, `jobs.py`.

**Evidence.** Tests exercise 500 followed by 204, stale timestamp, tampered payload and duplicate suppression. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for notifications?

**Answer.** Introduce an external relay or reviewed redrive for independent delivery SLAs. Outbox operation is at least once. The receiver must enforce freshness and atomically deduplicate event IDs.

## 24 · Identity, key handling and egress

**Problem.** Untrusted clients must not read other projects, recover stored secrets or reach private destinations.

**Requirements.** Scope tokens, encrypt stored credentials and validate outbound targets.

**Implemented.** Static project bearer tokens resolve roles. Fernet encrypts stored secrets. Custom hosts are allowlisted, checked for public DNS results and pinned to approved IPs with TLS SNI.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- JWT enables service-wide verification but introduces issuer, revocation and expiry concerns.
- Managed identity and server-side sessions provide rotation or revocation at the cost of extra infrastructure.

**Selection and trade-off.** The current controls are practical for a trusted operator. Environment key compromise, browser token exposure and a compromised all-project worker remain material.

**Reconsider when.** Use managed identity, a secret manager and network egress policies for external multi-tenant deployment.

**Implementation.** `api.py`, `providers.py`, `operations.py`, `docs/THREAT_MODEL.md`.

**Evidence.** Project and viewer tests, rejected internal hosts and signature verification tests. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for identity, key handling and egress?

**Answer.** Use managed identity, a secret manager and network egress policies for external multi-tenant deployment. The current controls are practical for a trusted operator. Environment key compromise, browser token exposure and a compromised all-project worker remain material.

## 25 · Distributed spending

**Problem.** Concurrent batches can exceed a budget if checks and updates are separate.

**Requirements.** Reserve a pessimistic request and cost estimate before inference.

**Implemented.** A conditional SQL upsert updates the UTC-day project ledger in the same transaction as the batch reservation.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- A Redis token balance is fast but must reconcile with durable SQL evidence after crashes.
- Post-charge accounting measures spend more closely but cannot stop overlapping requests before they bill.

**Selection and trade-off.** Reservations intentionally survive ambiguous dispatch. Provider prices and hidden tokens can differ from estimates.

**Reconsider when.** Implement provider-side limits and reconciliation for actual monetary ceilings.

**Implementation.** `operations.py`, `workflow.py`, `db.py`.

**Evidence.** Concurrent quota test allows five competing micro-USD reservations and rejects the rest. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for distributed spending?

**Answer.** Implement provider-side limits and reconciliation for actual monetary ceilings. Reservations intentionally survive ambiguous dispatch. Provider prices and hidden tokens can differ from estimates.

## 26 · Frontend rendering and state

**Problem.** Operators need live progress and chart evidence with small deployment footprint.

**Requirements.** Keep client state scoped to one workspace and accessible on small screens.

**Implemented.** Next.js serves a static route with a React client, hash navigation, local state and Recharts. The browser polls the API.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- React with Vite would reduce framework features but require a separate server choice for static hosting.
- SSR can preload data but bearer-token handling and frequent run updates complicate caching.

**Selection and trade-off.** A straightforward client preserves composable views. Polling repeats work and session storage is exposed to XSS.

**Reconsider when.** Use server federation and managed sessions when multi-user navigation or server rendering becomes a requirement.

**Implementation.** `web/app/page.tsx`, `web/app/layout.tsx`, `web/next.config.mjs`.

**Evidence.** Playwright checks responsive rendering, decisions and evidence labels. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for frontend rendering and state?

**Answer.** Use server federation and managed sessions when multi-user navigation or server rendering becomes a requirement. A straightforward client preserves composable views. Polling repeats work and session storage is exposed to XSS.

## 27 · Progress transport

**Problem.** Run changes should appear without reconnect complexity.

**Requirements.** Observe queued, candidate and completed states across multiple clients.

**Implemented.** The browser polls and the persisted API is the source of truth.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- SSE offers a simple one-way stream with event IDs and reconnect handling.
- WebSockets support commands and real-time fanout but increase routing and auth complexity.

**Selection and trade-off.** Polling works on static gateways and persists through restarts. Many idle clients multiply requests.

**Reconsider when.** Move to SSE and a bounded event journal if progress latency or idle traffic matters.

**Implementation.** `web/app/page.tsx`, `api.py`, `workflow.py`.

**Evidence.** Browser tests wait for candidate and confirmed states. Throughput tests measure recent API routes. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for progress transport?

**Answer.** Move to SSE and a bounded event journal if progress latency or idle traffic matters. Polling works on static gateways and persists through restarts. Many idle clients multiply requests.

## 28 · Deployment, checks and telemetry

**Problem.** Deployments need reproducible migrations and debuggable failures.

**Requirements.** Run the same code in native development and isolated integration tests.

**Implemented.** Docker Compose hosts API, web, worker, Beat, PostgreSQL and Redis. CI runs pytest, mypy, Ruff, Playwright and Compose smoke. API metrics and tracing hooks expose operational signals.

**Alternatives and comparison (theoretical unless linked to measured evidence).**

- Kubernetes provides orchestration, readiness and scaling at higher operational cost.
- Managed platform services offload databases and workers but need separate IAM, networking and checkpoint configuration.

**Selection and trade-off.** Compose is suitable for local and single-host use. It has no rolling HA guarantees or preconfigured external trace export.

**Reconsider when.** Adopt managed PostgreSQL and a staged deploy pipeline when uptime and backup objectives justify it.

**Implementation.** `compose.yaml`, `.github/workflows/check.yml`, `api.py`, `docs/OPERATIONS.md`.

**Evidence.** Recent runs verify images, migrations, browser and scheduled work. Production observability requires external collection. See [validation report](VALIDATION_REPORT.md) and [final engineering report](FINAL_ENGINEERING_REPORT.md).

**Interview question.** What would prompt a different choice for deployment, checks and telemetry?

**Answer.** Adopt managed PostgreSQL and a staged deploy pipeline when uptime and backup objectives justify it. Compose is suitable for local and single-host use. It has no rolling HA guarantees or preconfigured external trace export.

## Audit addendum

**Remote model identity and cost.** The live harness qualifies the exact catalog variant and pins the provider route before reserving quota and dispatching. Querying the unsuffixed base model was cheaper to implement but selected the wrong endpoint catalog and rejected viable free routes. An external billing gateway could centralize control across products but would add service infrastructure. An operator-supplied static allowlist would remove catalog lookups while creating stale eligibility risk. Exact lookup preserves the campaign’s existing no-overage attestation and spend gates. It requires provider metadata availability, and a verified route can still return 429. The audit observed that outcome on the Google route and obtained a zero-cost response from the Liquid route. [Catalog qualification](../live_eval/catalog.py) · [Provider evidence](LIVE_MODEL_VALIDATION.md)

**Project authorization and deployment metrics.** Project data stays behind scoped tenant transactions. Process metrics moved behind the deployment operator token because those counters aggregate work across projects. Per-project metric registries could expose usage safely but introduce label cardinality and cleanup obligations. A separate private metrics bind address would provide stronger network isolation at the cost of server and deployment complexity. The current approach fits a single trusted operator and works with existing authenticated scrapers that use the operator token. Use a separate metrics listener or gateway identity when multiple production components need independent access. [API](../api.py) · [Security audit](SECURITY_AUDIT.md)

**Concurrent suite initialization.** First use lazily seeds a deterministic default suite. PostgreSQL now resolves simultaneous creation with its unique primary key and an atomic conflict clause. A project provisioning job could precreate suites but adds a lifecycle operation and would need upgrade handling. An application lock could serialize initialization but would require a shared coordination mechanism across replicas. The database primitive keeps the invariant near the stored data. SQLite retains its single-writer transaction. [API](../api.py) · [Database concurrency evidence](FAILURE_RECOVERY_REPORT.md)

**Campaign dispatch ownership.** Ordinary endpoint actions reject campaign-owned endpoints. The CLI controls route verification, intervention state and provider quotas. Routing campaigns through the normal scheduler would unify operations but requires persistent credentials and worker-side qualification, which are separate security and durability decisions. Duplicating campaign endpoints as regular endpoints would invite fingerprint and quota mismatch. The current choice keeps a fail-closed boundary and requires a supervised campaign runner. [API](../api.py) · [Campaign runner](../live_eval/runner.py)
