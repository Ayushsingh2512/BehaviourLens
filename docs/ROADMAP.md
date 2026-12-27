# Delivery status

## Implemented

- Foundation, SQL schema and offline simulator.
- Seven remote or local provider protocols plus simulator, 28 default probes, custom suites and versioned references.
- Corrected comparisons, targeted confirmation, intervention experiments and measured reports.
- LangGraph orchestration, Celery dispatch, incidents, webhook delivery and recovery.
- Thirteen dashboard views and browser lifecycle automation.
- Scoped access, encrypted credential storage, input validation, API telemetry, container definitions and CI.

## Remaining production work

- Verify provider-specific capabilities and pricing with authorized live credentials. The adapter matrix currently advertises protocol capabilities locally. It does not query provider catalogs for every model. Only the simulator and mocked network protocols are covered by tests.
- Validate the optional sentence encoder with a chosen model, language coverage and a calibrated threshold. The bundled offline path uses lexical overlap.
- Add cross-worker quotas, provider-specific hard spend enforcement, durable alert retries and webhook signing. Today the notification path favors deduplication over delivery retries.
- Harden for multi-tenant deployment with centralized identity, database row policies, managed keys, audit retention, managed telemetry export and sustained load testing.
- Add pagination and retention for long-running projects. The interface lists recent history and uses hash-based navigation. Investigations currently have one confirmation round.
- Calibrate on real incident labels, less pronounced changes and dependent samples. Include provider variability across regions. The measured results supplied here are synthetic.

## Local verification

- 13 Pytest tests passed. These include simulator scenarios, reference mismatches, project isolation, input validation, interrupted-graph resume, exhausted confirmation budgets and mocked protocol checks.
- Ruff passed. mypy was scoped to detector.py. The production Next.js build completed with TypeScript checks.
- The Chromium lifecycle test passed against a production Next.js bundle and the SQLite API. It exercised registration, baseline creation, schedule saving, JSON degradation, independent confirmation, incident inspection, responsive overview, benchmarks, resolution and custom suite creation.
- Docker built the Python runtime. Alembic migrated PostgreSQL to 001. A separate smoke run used actual Redis and Celery with a forced due time and reached CONFIRMED through the PostgreSQL-backed graph.
- The test results do not cover sustained load, real paid providers, or an external webhook receiver.
- The production dashboard image built successfully. The standalone Next.js server returned HTTP 200 with the BehaviourLens page on localhost. All project test services were stopped after verification.
