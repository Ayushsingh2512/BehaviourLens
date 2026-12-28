# Live model validation

The matrix, quota ledger, guarded transport, independent production investigations, exports, and dashboard projection are implemented. See [provider compatibility](PROVIDER_COMPATIBILITY.md), [methodology and commands](LIVE_EXPERIMENT_METHODOLOGY.md), and [limitations](LIVE_VALIDATION_LIMITATIONS.md).

Copy config/live-matrix.json to config/live.local.json to apply verified account controls. Use the shape in config/account-verification.example.json for the per-model account_verification field. The local file is ignored by Git. Keep keys exclusively in the environment or the existing local .env. Run status and verify before a one-call probe. The default remote entries intentionally carry no billing attestation. No paid fallback or billing change is part of the campaign.

## Actual local inference

The first local Qwen3 1.7B smoke test completed 99 of 100 inference calls. Both baseline panels provided 39 successful instruction responses, all of which passed. The unchanged control passed 20/20 checks and remained inconclusive overall. The controlled refusal was confirmed in a separate 20-call batch. Warm p50 and p95 were 734 ms and 2.19 s. The successful cold start took 43.7 s. API charges were $0. This was a one-probe smoke test. [Reproduction and evidence](QWEN3_LAPTOP_SMOKE.md)

### Qwen3 subtle punctuation experiment

The fixed-profile recipe specified a trailing period on a randomly selected 20% of instruction responses before collecting monitoring data. Two fresh reference panels, the unchanged control and intervention shared the same measurement fingerprint. The wrapper modified actual Qwen3 responses before validation, and the detector did not receive the intervention label. The first attempt stopped at a catalog timeout. A retry completed with the original settings and thresholds. [Prespecified protocol](SUBTLE_DRIFT_PROTOCOL.md) · [Recipe](../config/qwen3-subtle-drift.json)

| Phase | Successful inference | Passed instruction check | Classification |
| --- | ---: | ---: | --- |
| Reference panel A | 17/20 | 17/17 | Healthy baseline |
| Independent reference panel B | 20/20 | 20/20 | Healthy baseline |
| Unchanged control | 20/20 | 20/20 | Healthy |
| Punctuation intervention | 20/20 | 15/20 | Inconclusive |

The observed pass-rate change was **−25 percentage points**. The marginal 95% interval was −43.9 to −6.1 points. The simultaneous decision interval was −63.4 to +13.4 points. The raw p-value was **0.0150**, and the Bonferroni-adjusted p-value was **0.0300**, above the sequential threshold of **0.0025**. The intervention met the materiality floor, but the graph found insufficient statistical evidence and did not dispatch confirmation. The run classified in **16.34 s**. Detection delay is unavailable because there was no alert. The stable control's behavioral effect was 0, with adjusted p = 1.0.

The campaign made **80 requests**, including **77 successful responses**, with **1,848 input tokens**, **231 output tokens** and **$0 in API charges**. The successful calls had p50 **829 ms** and p95 **2.14 s**. The initial reference retained eight complete blocks after three request errors. The intervention had ten complete blocks. One episode at these sample sizes is underpowered for a general claim about subtle-drift detection. [Summary](live-validation/qwen3-subtle-summary.json) · [Per-window evidence](live-validation/qwen3-subtle-fixed-validation.jsonl) · [Per-observation measurements](live-validation/qwen3-subtle-observations.jsonl)

Use the isolated Windows setup in [the laptop smoke-test report](QWEN3_LAPTOP_SMOKE.md#reproduce-on-windows). Set fresh database and checkpoint paths and replace the last command with the following.

```powershell
uv run python -m live_eval run --config config/qwen3-subtle-drift.json --provider Ollama --model qwen3:1.7b --profile fixed --split validation --ledger .live-eval/qwen3-subtle-quota.db --output .live-eval/qwen3-subtle-results
```

## Final engineering audit connections

The audit reloaded the root `.env` and used the operator’s billing-disabled confirmation. OpenRouter qualification now queries the exact `:free` variant. The provider catalog published viable pinned routes on Google AI Studio and Liquid, each with supported controls and zero endpoint prices. All dispatches used the shared quota ledger and existing fail-closed rules. [Authenticated catalog and route evidence](audit-evidence/final-remote-preflight.json) · [OpenRouter free variant rules](https://www.openrouter.ai/docs/guides/routing/model-variants/free)

| Model | Status | Actual evidence |
| --- | --- | --- |
| `gemini-3.1-flash-lite` | PARTIALLY VERIFIED | Exact returned ID, successful connection and four more responses. Instructions, JSON and reasoning passed on the four-probe follow-up, while grounding failed its exact validator. The provider did not return a cost field; the operator confirmed billing was disabled. [Connection](audit-evidence/gemini-gemini-3.1-flash-lite-connection.json) · [Capability probes](audit-evidence/gemini-followup.json) |
| `google/gemma-4-26b-a4b-it:free` | BLOCKED | Pinned Google route returned 429. The shared ledger paused additional OpenRouter dispatches until cooldown. [Attempt](audit-evidence/openrouter-google_gemma-4-26b-a4b-it_free-connection.json) |
| `liquid/lfm-3-1.7b:free` | PARTIALLY VERIFIED | After cooldown, the exact pinned Liquid route passed the connection probe and reported zero cost. A baseline attempt received 16 successful responses before another 429. The remote reference and monitoring lifecycle remain incomplete. [Connection](audit-evidence/openrouter-followup.json) · [Baseline attempt](audit-evidence/openrouter-liquid_lfm-3-1.7b_free-fixed-calibration.json) |

Token and timing records are individual probe measurements. Gemini’s conservative experiment cap could not fit two fixed reference panels. OpenRouter’s verified Liquid route entered provider cooldown before completing its reference. The audit did not retry a full panel against the remaining allowance.

## Preregistered Qwen3 follow-up

The sensitivity profile collected 40 two-call blocks per panel under the unchanged detector. Both references and both unchanged-control panels scored 80/80. The intervention scored **60/80** on the initial panel and **65/80** on independent confirmation. The screen measured **−25 percentage points**, adjusted p **0.00001062**; independent confirmation measured **−18.75 points**, adjusted p **0.0001724**. The graph confirmed the behavioral incident about **377 seconds** after intervention calls began. The stable control was operationally degraded due to separately reproduced latency, with no behavioral alarm. [Preregistered design](AUDIT_POWER_PROTOCOL.md) · [Raw phases](audit-evidence/ollama-qwen3_1.7b-sensitivity-test.jsonl)

The reference, stable and intervention phases totaled **480/480 successful calls**, with 11,520 input tokens and 1,440 output tokens. Successful-call latency on those phases was **1.594 s median** and **4.829 s p95** while other audit workloads competed for the laptop. All inference was local at $0. The first recovery attempt recorded 100 successful calls, seven failures and 53 planned calls blocked by the cooldown gate. The unchanged recovery screen still passed 80/80 behavior checks. A retry recorded one timeout before cooldown resumed. After a separate warm-up, another attempt timed out verifying the local catalog and sent no campaign calls. The recovery classification remains incomplete. [Campaign history](audit-evidence/ollama-qwen3_1.7b-sensitivity-test.json) · [Warm retry outcome](audit-evidence/qwen3-power-warmed-recovery.txt)

Paired replay compared the same measurements under fixed and adaptive prefixes and the full sensitivity policy. Both 10-block profiles were inconclusive for the intervention. The observed zero reference variation kept adaptive sizing at 10 blocks under the existing substantial-effect design. Only the 40-block sensitivity profile confirmed this one controlled change. One episode cannot establish profile superiority or a real-model FPR. [Replay output](audit-evidence/qwen3-profile-replay.json) · [Per-call measurements](audit-evidence/qwen3-powered-observations.jsonl)

## Historical provider preflight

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

- A mocked inference adapter exercised the real graph, including fresh panels, a controlled JSON change, a configuration-change gate, and resume. A project-scoping regression checked the dashboard projection, and a local HTTPS fixture verified outbox delivery. [Current test counts and coverage](VALIDATION_REPORT.md#current-verification)
- Earlier mypy, Ruff, Next.js build and Chromium checks passed with the empty live-evaluation state. The Chromium check covered the existing responsive simulator workflow.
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

