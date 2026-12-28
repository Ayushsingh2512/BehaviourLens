# Final independent validation audit

**Readiness verdict: FUNCTIONAL PROTOTYPE.** BehaviourLens has demonstrated baseline collection, controlled drift confirmation and persisted evidence through its actual production graph. The [acceptance criteria](PRODUCTION_READINESS_CHECKLIST.md#acceptance-criteria) require representative detection, repeatable deployment and distributed recovery evidence before assigning a higher verdict.

| Area | Status | Evidence |
| --- | --- | --- |
| Requirements and API | PARTIALLY VERIFIED | [Traceability and endpoint coverage](REQUIREMENTS_TRACEABILITY.md) |
| Statistical reference checks and benchmark recounting | VERIFIED | [Statistical audit](STATISTICAL_CORRECTNESS_AUDIT.md) |
| Sufficiently powered results across real model use cases | PARTIALLY VERIFIED | [Actual live observations and limits](LIVE_MODEL_VALIDATION.md) |
| Provider cost controls and route identity | PARTIALLY VERIFIED | [Remote and local evidence](LIVE_MODEL_VALIDATION.md) |
| Security controls and package audit | PARTIALLY VERIFIED | [Security audit](SECURITY_AUDIT.md) |
| Reliability, recovery and persistence | PARTIALLY VERIFIED | [Recovery evidence](FAILURE_RECOVERY_REPORT.md) |
| Performance and concurrency | PARTIALLY VERIFIED | [Performance evidence](PERFORMANCE_REPORT.md) |
| Production deployment | BLOCKED | [Readiness checklist](PRODUCTION_READINESS_CHECKLIST.md) and [issue register](KNOWN_ISSUES.md) |

The benchmark recount independently reproduced 143 true detections, 17 misses and zero false alarms in 240 negatives for the historical sensitive profile. F1 was 0.9439. The 95% Wilson upper bound for the false-positive rate was 1.58%. An earlier validation ablation counted a premature alarm in the wrong denominator. The historical raw data was preserved and the implementation and regression test now separate that event. The confirmed local refusal smoke was real inference with a controlled output wrapper. The subtle punctuation control was held inconclusive and is preserved.

The audit restricted global metrics to operator credentials, prevented unguarded API use of campaign endpoints, made first-use PostgreSQL suite creation safe under duplicate inserts, and corrected OpenRouter exact-variant routing. Reproduction commands, logs and artifacts are linked from the individual reports.

## Final measurements and reproduction

- **45 backend tests passed** after removing the unnecessary SQLite writer lock from normal workspace polling. Runtime coverage was **89.63%**, and combined statement and branch coverage was **81.85%**. The latter remains below the 85% target. mypy covered 37 production sources. [Full suite](audit-evidence/final-pytest-verified.txt) · [Coverage](audit-evidence/final-verified-coverage.json)
- Both independent statistical mutants were detected by their regressions. One relaxed the minimum block guard and the other restored the premature-alert denominator defect. The runner applies changes only to in-memory copies and invokes the actual regression functions. [Mutation results](audit-evidence/mutation-results.json)
- The native Next.js production build completed and one Chromium lifecycle exercised all 13 views against the real API. It passed in 3.3 minutes after the SQLite fix. [Build](audit-evidence/final-frontend-build.txt) · [Browser results](audit-evidence/final-browser-retry.txt) · [Evidence screenshot](audit-evidence/browser-evidence.png) · [Settings screenshot](audit-evidence/browser-audit-settings.png)
- Native PostgreSQL 17.12 passed a fresh upgrade to revision 003, upgrade from 002 with retained data, RLS, 12 concurrent first-read API requests, backup/restore, and re-verification following restart. Locked Python installation and native SQLite migrations succeeded in an isolated environment. [Database results](audit-evidence/native-postgres-result.json) · [Clean Python installation](audit-evidence/clean-python-install.txt)
- Clean `npm ci` in two isolated directories stalled and was canceled, including the cache-only retry. The production frontend build used the existing installed dependency tree. The npm lockfile advisory audit completed independently and returned zero known advisories.
- Sustained native tests ran two approximately three-minute load levels with six concurrent simulator investigations each. At the higher load, 611 of 900 requests were accepted, 287 rate-limited and two failed at transport. This was local evidence under shared hardware load. [Performance detail](PERFORMANCE_REPORT.md)
- Qwen3 confirmed the prescribed punctuation change in independent calls. Fixed and adaptive paired replays were inconclusive. Gemini Flash-Lite and OpenRouter Liquid returned successful real responses without paid requests. OpenRouter’s Liquid baseline stopped at provider rate limiting, and one connected Gemini capability probe failed the strict grounding validator. [Live model evidence](LIVE_MODEL_VALIDATION.md)

```powershell
uv sync --locked
uv run --with coverage==7.18.1 coverage run --branch --source=api,archival,db,detector,jobs,operations,probes,providers,reliability,workflow,live_eval -m pytest -q -p no:faulthandler
uv run --with coverage==7.18.1 coverage report --precision=2
uv run python -m audit.verify_benchmarks docs/final-validation docs/audit-evidence/recomputed-final.json
uv run python -m audit.mutation_smoke
uv run python audit/subtle_power.py
uv run python -m audit.replay_profiles .live-eval/qwen3-power-app.db docs/audit-evidence/ollama-qwen3_1.7b-sensitivity-test.jsonl docs/audit-evidence/qwen3-profile-replay.json
Set-Location web
npm ci
npm run build
npx playwright test --workers=1
```

Remaining deployment gates include fresh production images and complete Compose startup, clean frontend dependency installation, live Redis and Celery worker interruption drills, production capacity and pool telemetry, heterogeneous live detection accuracy, full browser accessibility and permission behavior, remote provider baseline/monitoring completion, and combined coverage above the requested threshold. The [known issue register](KNOWN_ISSUES.md) scopes each outstanding limitation.
