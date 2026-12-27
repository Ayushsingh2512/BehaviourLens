# Operator guide

## A first investigation

1. Connect with the local project token. Open Providers and register the default Offline lab endpoint. Keep the simulator stable during baseline collection.
2. Open Baselines. Select Core behaviors v1 and collect a baseline. The default reference measures 28 prompts in two separately collected batches of 20 calls per prompt. Review the estimated cost before collecting a live reference.
3. When the baseline is HEALTHY, return to Baselines and save a monitoring interval. Set it to zero to pause. A schedule keeps its selected reference and suite until explicitly resaved.
4. Apply the json intervention. Wait for the schedule or use Run now. Investigations retains the candidate timestamp even if the confirmation completes between polls.
5. In Incidents, open the evidence. Check the effect direction, corrected probabilities, and block counts in both rounds. Expand the observation batches and compare probe IDs. Resolve the incident after triage. Apply recovery and run another check.
6. Repeat with outage and latency to exercise operational degradation. Create a new probe version to exercise incompatible configuration handling.

## Operation and recovery

Run the API, worker and Beat against one database and broker. Only one Beat instance should dispatch schedules. Each task uses a conditional lease and thread ID. A crashed worker can resume after lease expiry. A reserved batch with no committed observations represents an ambiguous upstream dispatch. It fails closed after bounded retries to avoid repeating paid requests. Collect a new run after investigating the failure. A completed batch can be replayed without contacting the provider.

Protect the database, backup files, broker and internal network. Store the encryption key separately from database backups. Restore them together. Test recovery in an isolated project. Never change the key without re-encrypting credentials first. Avoid concurrent deployments during migrations. Back up before downgrading. Revision 003 requires restoring archived payloads before the archive table can be removed.

## API access

Send the project token as a Bearer credential. BL_TOKEN grants admin rights to default. BL_ACCESS optionally holds a JSON mapping from additional random tokens to two-element arrays containing a project name and either viewer or admin. Configure it on the API process. Use long independently generated secrets. A viewer can read probe text and observations. No public signup is enabled.

BL_HOSTS accepts comma-separated exact public HTTPS hostnames for custom chat completions and webhook destinations. Use trusted hosts under operator control. Redirects and query credentials are unsupported. BL_OLLAMA is an operator-managed full chat endpoint. Container loopback refers to the worker itself. Configure an internal address if using a separate Ollama server.

## Monitoring

Use /health for liveness, /ready for SQL and broker connectivity, and authenticated /metrics for Prometheus. API spans are instrumented with OpenTelemetry. Configure a span processor and exporter before expecting traces outside the process. Keep access logs free of sensitive paths. Configure alerts from Settings and check delivery on the run. Receivers should deduplicate Idempotency-Key. Webhook failures leave incidents available on the dashboard and retry with exponential backoff. The receiver must check the signed timestamp and deduplicate the event ID. See STATISTICAL_VALIDATION.md.
