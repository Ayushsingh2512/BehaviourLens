# Security audit

| Control | Status | Evidence and residual risk |
| --- | --- | --- |
| Project API authorization | VERIFIED | The regression suite checks invalid tokens, unauthorized mutations, cross-project records and pagination cursors. Authorization now requires an explicit Bearer scheme. |
| Process-wide metrics authorization | VERIFIED | Project and viewer tokens can use their scoped project routes. `/metrics` now requires the deployment operator token because counters and process resource data are global. |
| Database isolation | VERIFIED | A real PostgreSQL 17.12 instance denied unauthorized reads and writes before and after restore/restart. The tenant API uses a constrained database role; worker and migration connections remain privileged. [Database evidence](FAILURE_RECOVERY_REPORT.md) |
| Outbound URL controls | PARTIALLY VERIFIED | Compatible adapters and webhooks validate approved HTTPS, reject non-public DNS answers and bind direct connections to the checked address. Fixture tests cover rejection and delivery. Infrastructure egress allowlisting and DNS policy are deployment obligations. [OWASP SSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) |
| Provider credentials and webhook secrets | PARTIALLY VERIFIED | Tests verify encrypted storage and omission from project state. The shared application key and deployment configuration still require secure distribution and rotation. |
| Webhook tampering and replay | PARTIALLY VERIFIED | The signed variant binds body, timestamp and event ID and uses an age window. The HTTPS receiver fixture deduplicates event IDs. Every production receiver must maintain its own replay store and decide retention. |
| CORS, payload size and request rate checks | VERIFIED | Explicit origin policy and allowed methods are configured. Local API tests cover oversized requests and the request cap. The limiter is per process and does not provide fleet-wide throttling. |
| SQL injection and browser rendering | PARTIALLY VERIFIED | ORM bindings are used for project and resource checks. Frontend provider values are rendered through React. A complete independent deployment hardening and accessibility review is outside the available browser samples. |
| Campaign-only adapter boundary | VERIFIED | Ordinary scheduling and investigation actions now reject guarded campaign endpoints before enqueue. The CLI remains the owner of provider qualification and inference for those endpoints. |
| Dependency visibility | PARTIALLY VERIFIED | The locked Python runtime audit found zero known advisories in 85 dependencies. The npm lockfile audit returned zero known advisories across 186 lockfile entries. Container image and OS package exposure remain unverified. [Python results](audit-evidence/final-python-audit.json) · [npm results](audit-evidence/final-npm-lock-audit.json) |

No real API key, webhook signing key, or project token is included in the audit artifacts. The `.env` was read for authorized provider validation and left untouched.
