# BehaviourLens validation report

## Historical synthetic validation

The simulator ran **1,500 controlled episodes** with disjoint seeds. Calibration used 300, validation used 400, and the held-out test used 800. Each episode had up to 20 scheduled checks. The held-out split evaluated fixed-size sequential screening with independent confirmation. The two eligible confirmation methods tied on validation F1, including when subtle and gradual shifts were counted. Fixed sizing averaged 11,379 calls per primary validation episode versus 13,014 with adaptive sizing. That 12.6% reduction determined the selection.

| Held-out metric | Substantial shifts and controls, n=640 | All shifts and controls, n=800 |
| --- | ---: | ---: |
| Precision | 100% (97.66–100%) | 100% (98.42–100%) |
| Recall | 100% (97.66–100%) | 75.00% (69.98–79.43%) |
| F1 | 1.000 | 0.857 (0.823–0.886) |
| False positive rate | 0% (0–0.79%) | 0% (0–0.79%) |
| False negative rate | 0% (0–2.34%) | 25.00% (20.57–30.02%) |
| Inconclusive at final check | 30.00% (26.58–33.66%) | 32.50% (29.34–35.82%) |
| Mean delay after onset among detections | 1.16 checks (0.88–1.46) | 2.73 checks (2.37–3.08) |
| Mean total probe calls per episode | 11,382 | 10,955 |
| Estimated API spend per episode | USD 1.71 (1.64–1.77) | USD 1.64 (1.59–1.70) |

Intervals are 95% Wilson intervals for rates. Delay and nominal spend use an episode bootstrap. See [tradeoff intervals](validation/tradeoffs.json). F1 uses an episode bootstrap. The substantial-cohort bootstrap degenerates at 1.000 because the observed rows have zero errors. The precision and recall intervals show finite-sample uncertainty. Actual API cost was USD 0. Estimated costs use 150 tokens per call at USD 1 per million tokens and include both baselines. Operational runs and inconclusive runs remain in the denominators. Primary confusion counts were 160 TP, 0 FP, 480 TN and 0 FN. All-shift counts were 240 TP, 0 FP, 480 TN and 80 FN.

| Validation ablation | Primary F1 | All-shift F1 | False positive rate |
| --- | ---: | ---: | ---: |
| Fixed pass-rate threshold | 0.775 | 0.871 | 18.67% |
| Single-look significance | 0.988 | 0.938 | 0.83% |
| Sequential correction only | 1.000 | 0.865 | 0.00% |
| Fixed sizing and confirmation | 1.000 | 0.857 | 0.00% |
| Adaptive sizing and confirmation | 1.000 | 0.857 | 0.00% |

Independent recomputation found one pre-onset alarm in the historical fixed-threshold validation ablation. The published FPR was 18.67% because that positive episode entered the negative denominator. Restricting that denominator to genuine negative episodes gives **44/240, or 18.33%**. The revised evaluator reports pre-onset alarms separately and still penalizes them in precision and F1. The selected held-out results above were unchanged. [Independent recomputation](audit-evidence/recomputed-original.json)

## Failure cases and cost

All 160 substantial shifts and 80 gradual shifts were detected. The substantial shifts were generated as a 0.48 decline in the targeted family’s pass probability. All 80 subtle shifts were missed. They were generated as a 0.14 decline, around or below several materiality floors. Of those episodes, 68 ended inconclusive and 12 healthy. Healthy means the run ruled out the predefined substantial effect under the model assumptions. The relatively small number of block observations, conservative sequential allocation and requirement to replicate explain the weak subtle sensitivity. A future experiment needs a smaller prespecified detectable effect and a larger independent reference or a longer observation plan, followed by a fresh held-out split.

All 80 correlated negative episodes ended inconclusive. Within-block correlation raised variance, so absence of false alarms in that cohort came with low decision coverage. All 80 missing-block episodes were also inconclusive. All 80 latency and 80 outage episodes produced operational outcomes without behavioral alarms. No pre-onset alarm occurred. The simulation includes within-block dependence and shared references across looks. Unmodeled dependence across blocks can distort interval coverage and error control. The gradual/abrupt history label needs separate validation from alarm detection.

The independent semantic check ran MiniLM-L6-v2 at revision c9745ed1d9f207416be6d2e6f8de32d1f16199bf. At the existing 0.65 cutoff it correctly classified 6/12 labeled pairs versus 4/12 for lexical overlap. Both methods confuse some contradictions with paraphrases, and the sample is too small to justify production threshold tuning. The main simulator benchmark used generated semantic scores. See [labeled rows](validation/semantic.json).

The native 90-second six-client load run issued 1,603 measured requests at 17.77 requests/s. It returned 359 HTTP 200s and 1,244 HTTP 429s, with no recorded transport failures. Median latency was 109 ms, p95 343 ms and p99 594 ms across all responses. This exercise verified the process-level request limiter. It did not establish accepted-request capacity under sustained production load. See [load output](validation/load.json). A separate 180-second test below the rate limit returned 345 HTTP 200s at 1.91 requests/s, with p50 15 ms, p95 31 ms, and p99 55 ms. See [steady-load output](validation/load-steady.json).

## Reproduction and artifacts

- [Calibration results](validation/calibration.json), [raw episodes](validation/calibration.jsonl), and [precision–recall plot](validation/calibration-precision-recall.svg)
- [Validation results](validation/validation.json), [raw episodes](validation/validation.jsonl), and [precision–recall plot](validation/validation-precision-recall.svg)
- [Held-out results](validation/test.json), [raw episodes](validation/test.jsonl), and [precision–recall plot](validation/test-precision-recall.svg)
- [Frozen selection](validation/selection.json) and [methodology and commands](STATISTICAL_VALIDATION.md)
- [Provider compatibility](PROVIDER_VALIDATION.md) and [archived benchmark-era coverage output](validation/coverage.txt)


## Current verification

The complete backend suite passed **45 tests in 197.20 seconds**. Statement and branch coverage was **89.63% for the ten runtime modules** and **81.85% combined** after including the live-evaluation package. Combined statement coverage was 84.43% and branch coverage was 73.96%. The combined result remains below the 85% target. Chromium passed the 13-view lifecycle after the SQLite polling fix. [Test output](audit-evidence/final-pytest-verified.txt) · [Runtime coverage](audit-evidence/final-verified-runtime-coverage.txt) · [Combined coverage](audit-evidence/final-verified-combined-coverage.txt) · [Browser output](audit-evidence/final-browser-retry.txt)

Mocked provider requests exercise protocol parsing, error handling, and LangGraph integration. Actual Ollama runs are reported in the [live validation report](LIVE_MODEL_VALIDATION.md), with raw run records and actual token and latency counts. Earlier PostgreSQL, Celery, Docker and Chromium results describe the environment used for those runs. [Engineering verification history](FINAL_ENGINEERING_REPORT.md)

## Verification commands

```sh
uv sync --locked
uv run alembic upgrade head
uv run ruff check .
uv run mypy --check-untyped-defs $(find . -maxdepth 1 -name "*.py" ! -name "test_*.py") migrations
uv run --with coverage==7.18.1 coverage run --branch --source=api,archival,db,detector,jobs,operations,probes,providers,reliability,workflow,live_eval -m pytest -q
uv run --with coverage==7.18.1 coverage report --precision=2 --omit='*/live_eval/*'
uv run --with coverage==7.18.1 coverage report --precision=2
docker compose build api web
docker compose up -d --no-build worker beat
docker compose run --rm --no-deps api python smoke.py
```

For the browser test, run `npm ci`, `npm run build`, `npx playwright install chromium`, then `npx playwright test` from web. To avoid port conflicts, set BL_TEST_API_PORT and BL_TEST_WEB_PORT. Set NEXT_PUBLIC_API to the same API address before the frontend build. Playwright uses an isolated SQLite database and a random project token.

For the load probe, use a disposable running instance and run `uv run python load_check.py --seconds 90 --workers 6`. Repeat with `--seconds 180 --workers 1 --interval 0.5` for the below-limit run. The default target is localhost. The historical load runs used the simulator. Production deployment still needs representative longer load tests and environment-specific verification.
