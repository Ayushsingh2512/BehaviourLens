# Live model validation

The matrix, quota ledger, guarded transport, independent production investigations, exports, and dashboard projection are implemented. See [provider compatibility](PROVIDER_COMPATIBILITY.md), [methodology and commands](LIVE_EXPERIMENT_METHODOLOGY.md), and [limitations](LIVE_VALIDATION_LIMITATIONS.md).

Copy config/live-matrix.json to config/live.local.json to apply verified account controls. Use the shape in config/account-verification.example.json for the per-model account_verification field. The local file is ignored by Git. Keep keys exclusively in the environment or the existing local .env. Run status and verify before a one-call probe. The default remote entries intentionally carry no billing attestation. No paid fallback or billing change is part of the campaign.

## Campaign evidence

The preflight evaluated all 11 matrix entries. The remote entries had no available credentials. The configured Ollama loopback endpoint returned a connection error for all three candidates. This iteration dispatched **zero live inference calls**, so no live accuracy, latency, exact returned model, or account billing metrics are available. Prior synthetic results remain in the original engineering reports.

| Provider | Requirement currently missing |
| --- | --- |
| Gemini | GEMINI_API_KEY plus verified model eligibility on a billing-disabled project |
| Groq | GROQ_API_KEY and effective free-plan model limits with paid overage disabled |
| OpenRouter | OPENROUTER_API_KEY, endpoint-qualified zero-price route, and no-overage verification |
| Cerebras | CEREBRAS_API_KEY and verified nonbillable trial balance |
| Cloudflare | CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, and verified Workers Free conditions |
| Ollama | Reachable loopback server with the exact local model already downloaded |

The example seven-probe suite needs **280 calls** for two fixed reference panels or **1,120 calls** for two sensitivity panels. Every remote entry exceeds its conservative default matrix allowance even at fixed sizing. Actual account limit verification may change the plan. A single authorized connection call would still establish connectivity, and a quota-constrained campaign would remain underpowered. With the design assumption of block SD 0.12, effect 0.14 and 90% target power, the normal approximation calls for 38 blocks per arm at the configured corrected threshold. This is a planning estimate, not achieved power.

- [Model-by-model preflight](live-validation/preflight.json)
- [Fixed reference plan](live-validation/plan-fixed.json)
- [Sensitivity reference plan](live-validation/plan-sensitivity.json)

## Offline and production verification

- The backend suite passed 32 tests in 281.46 seconds. The live campaign test used a mocked inference adapter with the real graph. It collected fresh panels, confirmed a controlled JSON change, stopped a configuration-change run before dispatch, and resumed without replay. A project-scoping regression test checked the dashboard projection. A separate self-signed local HTTPS fixture verified outbox delivery and deduplication while overriding destination admission only inside the fixture.
- Runtime module line and branch coverage was 89.06%. Combined coverage including the new CLI and plotting modules was 75.10%, below the 85% target. mypy passed across 37 sources, Ruff passed, and the Next.js build and Chromium lifecycle passed with the empty live-evaluation state and existing responsive workflow. See [runtime coverage](live-validation/runtime-coverage.txt) and [combined coverage](live-validation/coverage.txt).
- The 120.23-second native load run served 211 HTTP 200s at 1.75 reads/s. p50 was 24.64 ms, p95 101.90 ms and p99 294.76 ms. Six simulator investigations confirmed. Queue-wait p95 was 6.91 s and processing p95 was 1.28 s, each based on six runs. The Uvicorn process used 8.91 CPU seconds during the window. Windows reported a process cleanup timeout after the measurements; the harness now explicitly terminates a stuck launcher. See [load data](live-validation/native-stress.json). This is local stress evidence and leaves production-scale capacity open.
- A fresh advisory check reported no known advisories in the checked dependency sets. See [Python advisories](live-validation/python-audit.json) and [npm advisories](live-validation/npm-audit.json).
- Existing PostgreSQL RLS and migration 003 evidence remains in the [engineering report](FINAL_ENGINEERING_REPORT.md). The isolated Docker build reached the BuildKit bake definitions and then stopped reporting progress. It was canceled before either image finished. The fresh Compose migration and live database, Redis and Celery recovery drills remain open, along with production-scale load, database query tuning under that load, and a full accessibility audit.

## Verification commands

```powershell
uv run pytest -q
uv run ruff check .
$backend = Get-ChildItem -File *.py | Where-Object Name -NotLike 'test_*.py' | ForEach-Object Name
uv run mypy --check-untyped-defs $backend live_eval migrations
docker compose -p behaviourlens-live-verify build api web
docker compose -p behaviourlens-live-verify up -d --wait
./verify_faults.ps1 -Project behaviourlens-live-verify
Set-Location web
npm ci
npm run build
npx playwright test
```

