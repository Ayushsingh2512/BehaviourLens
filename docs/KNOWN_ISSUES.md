# Known issues

| ID | Priority | Status | Issue and disposition |
| --- | --- | --- | --- |
| AUD-01 | P1 | VERIFIED | Fixed counting of premature positive alarms in the synthetic FPR denominator. Regression checks partition counts and keep the penalty in event precision and F1. |
| AUD-02 | P1 | VERIFIED | Fixed qualification against the wrong OpenRouter model slug. The exact verified free variant is now used for endpoint metadata. Provider fallback and spend checks remain in force. |
| AUD-03 | P1 | VERIFIED | Fixed ordinary API scheduling of campaign-owned endpoints, which the normal scheduler cannot run safely. A regression checks all four actions reject before queueing. |
| AUD-04 | P1 | PARTIALLY VERIFIED | A first-visit race in PostgreSQL default suite creation now uses `ON CONFLICT DO NOTHING`. SQLite already serialized creation. See the database evidence for live concurrency. |
| AUD-05 | P1 | VERIFIED | Restricted unscoped process metrics to the operator token and rejected token values sent without the Bearer scheme. API authorization regression included. |
| AUD-06 | P1 | BLOCKED | Docker image rebuild and multi-service failure drill remain blocked by stalled daemon operations in the Windows environment. |
| AUD-07 | P2 | PARTIALLY VERIFIED | One subtle drift episode was inconclusive. Small reference sizes, serial correlation and sequential correction reduce power. The audit runs a larger preregistered comparison with the original thresholds. |
| AUD-08 | P2 | PARTIALLY VERIFIED | The application limiter is process-local. A multi-replica deployment needs a gateway-level policy and representative saturation tests. |
| AUD-09 | P2 | MISSING | The application does not keep a separate explicit baseline approval event or database-enforced immutability boundary for privileged workflows. |
| AUD-10 | P2 | PARTIALLY VERIFIED | Receipt of a response immediately before a worker crash can remain ambiguous. The durable reservation avoids replay during graph recovery but does not prove provider-side exactly-once execution. |
| AUD-11 | P2 | BLOCKED | Campaigns that cannot fit both reference panels within daily quota cannot proceed with the current planner. CLI resumption preserves completed phases, but does not accumulate an incomplete provider panel across reset days. |
| AUD-12 | P2 | PARTIALLY VERIFIED | Multi-window profile tuning and accuracy in live heterogeneous traffic are unverified. The local and remote audit probes are controlled and narrowly scoped. |
| AUD-13 | P1 | VERIFIED | Browser execution exposed SQLite writer contention when polling an existing workspace. State reads now take a writer lock only for first-time initialization. A regression holds a separate write reservation and asserts existing state stays readable. |
| AUD-14 | P2 | BLOCKED | Clean npm installation stalled in isolated stages on this host. The native production build and lockfile advisory audit completed separately. |
