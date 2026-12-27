# Threat model

Trust the local operator, container images, database and deployment environment. Treat model output, imported prompts, custom endpoint URLs, and webhook destinations as untrusted.

| Risk | Control | Residual exposure |
| --- | --- | --- |
| Cross-project reads | Bearer tokens map to scoped roles. Public resource lookups include the project. PostgreSQL enforces a scoped role for API transactions. | Application owner and worker credentials can bypass row policies. |
| Credential disclosure | Fernet-encrypted endpoint and hook secrets, write-only credential fields, generic validation and provider errors | Project tokens live in tab session storage. Host access or script injection can compromise them. |
| SSRF | Trusted exact HTTPS hostname list, public IP checks, pinned DNS results, TLS hostname verification, no redirects or proxy environment | Operators control the separate Ollama destination. Restrict egress independently. |
| Malicious imports | Safe YAML, forbidden aliases, body limits, bounded probe schema, no dynamic evaluators | Prompts remain visible to project viewers. Do not include confidential data. |
| Cost and availability | Per-run and cross-worker daily reservations, circuit breaker, per-process concurrency and throttling, API request limits | Schedules repeat. A provider may price hidden usage differently. Use upstream quotas. |
| Replay | SQL lease, unique batches, deterministic incident and notification identity | A webhook may fail after reservation. Check the dashboard. |

Keep the service on loopback. Before remote access add TLS, centralized identity and token rotation, distributed quotas, restrictive CORS and a trusted proxy, retention controls, protected log storage and database backups. Do not log request headers, raw webhook paths or response bodies. Webhook paths may contain secrets. Leave HTTP client debugging disabled. No external security audit has been performed.
