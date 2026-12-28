# Final engineering report

## Detector and measurements

The new sensitivity experiment used 720 episodes across separate calibration (120), validation (200) and held-out (400) datasets. Seeds and scenario settings differ from the original 1,500-episode evaluation. The candidates retained independent screening and confirmation reference panels, a per-reference 20-look allowance, and Bonferroni correction. The experiment ran up to ten monitoring windows per episode. Validation compared ten blocks, 40 blocks with existing effect floors, and 40 blocks with half-size materiality floors. It selected the third profile by substantial-shift and false-positive gates, then all-shift F1, then cost. The frozen selection was recorded before opening the test split.

| Held-out result | Fixed profile | Selected sensitive profile |
| --- | ---: | ---: |
| Subtle detections | 1/80 | 63/80 |
| Substantial detections | 39/40 | 40/40 |
| False behavioral alarms | 0/240 | 0/240 |
| All-shift precision | 100% | 100% |
| All-shift recall | 46.88% | 89.38% |
| All-shift F1 | 0.638 | 0.944 |
| Final inconclusive | 42.75% | 0.25% |
| Mean delay among detected shifts | 2.84 checks | 0.99 checks |
| Mean total probe calls | 6,747 | 23,992 |
| Estimated API cost per episode | USD 1.01 | USD 3.60 |

The sensitive profile still missed 17 subtle shifts and fell short of 0.95 all-shift F1. Zero alarms across 240 negative cases gives a Wilson 95% upper bound of approximately 1.58%. All 40 substantial cases were detected, but that sample gives a recall lower bound of approximately 91.2%. All-shift recall was 89.38% (95% Wilson CI 83.64–93.26%), with F1 0.944 (episode-bootstrap CI 0.916–0.968). The JSON reports include Wilson intervals, bootstrap F1 intervals, confusion counts, and run costs. Raw results use no paid provider calls. Estimates use 150 tokens per call at USD 1 per million tokens, including reference and confirmation calls.

The sensitive profile spent about 3.56 times the calls of the fixed profile and is opt-in. Set BL_SENSITIVE_PROFILE=1 on the API and worker processes and collect a new reference. The core suite needs up to 4,480 reference calls for the full profile. The default request cap is smaller and can truncate the plan. Compare spend and baseline variance before enabling. The new semantic evaluator revision intentionally makes older reference fingerprints incompatible. Collect a fresh reference before resuming scheduled comparisons.

The scenarios include stable, correlated, bursty, missing, outage, latency, substantial, gradual and subtle observations. Synthetic correlation does not establish robustness to all correlations across blocks or live-provider reference shifts. The benchmark tests incident detection, not the correctness of the descriptive abrupt or gradual trend label.

- [Calibration](final-validation/calibration.json) and [raw episodes](final-validation/calibration.jsonl)
- [Validation](final-validation/validation.json), [raw episodes](final-validation/validation.jsonl), and [selection](final-validation/selection.json)
- [Held-out results](final-validation/test.json) and [raw episodes](final-validation/test.jsonl)
- [Original study and confidence intervals](VALIDATION_REPORT.md)

## Engineering changes

- PostgreSQL API transactions switch to a non-bypass tenant role and set the project for scoped records, quotas, observation batches and archives. Internal workers and migration credentials remain trusted.
- Completed monitoring batches age from hot JSON into a transactionally linked compressed archive, preserving the original evidence API. Baselines and unfinished batches stay hot. Storage remains in PostgreSQL and there is no automated raw observation deletion.
- Dependency readiness reports 503 for SQL or broker failure while process liveness stays independently available. Native scheduling recovers from transient database failures. Queue timing records the first durable claim for new runs.
- The semantic evaluator applies explicit contradiction guards for short English probe answers with conflicting values, weekdays or selected opposing verbs. MiniLM remains optional. At the fixed 0.65 cutoff, pinned MiniLM scored 17/20 with the guard (95% Wilson CI 64.0–94.8%) versus 11/20 without it (34.2–74.2%). This small curated comparison supports the guard for the tested conflict types. It does not establish general entailment accuracy. See [labeled outcomes](final-validation/semantic.json).

## Architecture and interviews

- [Engineering decision book](SYSTEM_DESIGN_DECISIONS.md)
- [High-level design](HIGH_LEVEL_DESIGN.md), [low-level design](LOW_LEVEL_DESIGN.md), [data flow](DATA_FLOW.md), and [database design](DATABASE_DESIGN.md)
- [Scalability](SCALABILITY_ANALYSIS.md), [failure modes](FAILURE_MODES.md), and [security architecture](SECURITY_ARCHITECTURE.md)
- [80 technical interview questions and answers](INTERVIEW_GUIDE.md)
- [Recorded dashboard walkthrough](behaviourlens-demo.webm)

## Verification results

- The backend suite passed 25 tests with 89.42% combined line and branch coverage across ten runtime modules. The full backend mypy run passed on 27 source files. Ruff passed. See [coverage details](final-validation/coverage.txt).
- The native Next.js production build and isolated recorded Chromium workflow passed. The walkthrough captures a baseline, simulator intervention, confirmed incident, and evidence inspection.
- Tests cover atomic quota reservations, expired lease recovery, duplicate and ambiguous phases, webhook retries and signatures, provider HTTP 429s, readiness error paths, archive retrieval and project-scoped history.

- PostgreSQL migration 003 and archive read-through passed against a real PostgreSQL service. The lower-privilege role denied unfiltered cross-tenant reads and cross-tenant inserts. Both the built API image and a read-only source mount passed the same policy smoke test. The direct SQL check independently confirmed migration 003 and rolled back its test rows.

- Dashboard container packaging remained unverified in this environment. The first build exceeded the default prerender timeout. A retry with a 240-second prerender allowance hit a Docker engine deadline. The alternate builder stalled creating its first intermediate container. The native production build and recorded Chromium test completed.
- Real Redis and database stop/restart and worker-kill drills did not complete. Docker stalled launching the isolated fault-test API. The 503 readiness response paths, archived evidence access, checkpoint resume, quota contention, notification retry and upstream 429 handling were exercised in automated tests. The fault drill is scripted for execution on a responsive Docker engine.

## Reproduce

```sh
uv sync --locked
uv run alembic upgrade head
uv run ruff check .
uv run mypy --check-untyped-defs $(find . -maxdepth 1 -name "*.py" ! -name "test_*.py") migrations
uv run --with coverage==7.18.1 coverage run --branch --source=api,archival,db,detector,jobs,operations,probes,providers,reliability,workflow -m pytest -q
uv run --with coverage==7.18.1 coverage report --precision=2 -m
uv run python validate_sensitive.py calibration --output .verification-sensitivity
uv run python validate_sensitive.py validation --output .verification-sensitivity
uv run python validate_sensitive.py test --output .verification-sensitivity
uv run python stress_check.py --seconds 300
docker compose build api web
docker compose -p behaviourlens-engineering up -d --no-build worker beat
docker compose -p behaviourlens-engineering run --rm --no-deps api python smoke_rls.py
docker compose -p behaviourlens-engineering run --rm --no-deps api python smoke.py
```

On PowerShell 7, run .\verify_faults.ps1 against the dedicated Compose test project to exercise readiness under stopped dependencies and worker restart. This command intentionally interrupts test containers. For the browser run execute npm ci, npm run build, npx playwright install chromium, and npx playwright test in web. Set BL_DEMO_VIDEO=1 to save a local workflow recording. To use a separate port, set BL_TEST_API_PORT, BL_TEST_WEB_PORT and the matching NEXT_PUBLIC_API before building.

## Sustained local load

A 300.25-second native SQLite run issued 520 measured reads at 1.73 requests/s. It returned 519 HTTP 200s and one transport error. Accepted-request latency was 22.18 ms p50, 66.52 ms p95 and 278.71 ms p99. Six concurrently enqueued simulator investigations reached CONFIRMED. Their queue wait was 2.56 s p50, 4.42 s p95 and 4.58 s p99. Their processing time was 0.81 s p50, 1.46 s p95 and 1.58 s p99. With six observations the upper percentiles are descriptive. This run measured a single native API process, not multi-host or real-provider capacity. The first Windows resource snapshot identified the launcher, so its resource counters are excluded from conclusions. A separate 180.20-second run measured the Uvicorn process itself. It returned 312 HTTP 200s at 1.73 requests/s with 75.21 ms p95 and 355.91 ms p99. The process used 11.39 CPU seconds during the window. Working-set snapshots were 92.6 MB at the start and 25.4 MB at the end. These are snapshots rather than a peak or a leak test. The measurements completed before a Windows temporary-file cleanup error. See [raw load results](final-validation/stress.json) and [resource run](final-validation/stress-resources.json).

## Dependency audit

The Python advisory scan examined 85 pinned packages and reported no known vulnerabilities. npm audit reported zero advisories in the checked tree. Advisory databases are incomplete and results vary over time. See the [Python report](final-validation/python-audit.json) and [npm report](final-validation/npm-audit.json).

## Deployment boundaries

Authorized live provider credentials and an external deployment target were unavailable. Provider claims remain limited to mock protocol validation and published configuration assumptions. The PostgreSQL tenant role is a defense against missing query predicates, not isolation from the application or owner credentials. A multi-tenant release still needs distinct process identities, credential rotation, network egress policy, managed backup and restore, and long-duration live-like load and reliability measurements. The local Compose configuration is the verified deployment shape.

