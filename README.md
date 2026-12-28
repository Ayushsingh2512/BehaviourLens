# BehaviourLens

BehaviourLens runs repeatable probes against a model endpoint, compares the resulting measurements with a versioned baseline, and investigates anomalous changes using fresh observations. A confirmed incident means that an effect reproduced under the measured configuration. It cannot establish why the behavior changed or prove a model replacement.

## Run locally

Use Docker Desktop with Linux containers and Python 3.12 or newer. Initial installation needs internet access for dependencies. Offline simulation then runs without credentials or external model downloads.

```sh
python init_env.py
docker compose build api web
docker compose up -d --no-build
```

Run the first command only on a fresh checkout. It generates local credentials and refuses to overwrite an existing .env. Open http://localhost:3000 and enter BL_TOKEN from .env. The API listens on http://127.0.0.1:8000. Keep .env private. Run docker compose down to stop the services and preserve data.

## Quick experiment

1. In **Providers**, register the default simulator. Leave its request cap at 1200.
2. In **Baselines**, collect Core behaviors v1. Wait for HEALTHY and return to Baselines.
3. Save a monitoring interval. Apply **json** in Simulator intervention, then choose **Run now** to trigger the same comparison immediately.
4. Open **Incidents → View evidence** to inspect the candidate, targeted confirmation, confidence intervals and measured observations. Use **recovery** to restore normal simulator behavior.

A default reference sends 1,120 probe calls across two batches. The default on-demand request budget is 1,200 calls per run. Review pricing and reduce the suite before registering a live provider. Scheduled checks repeat until paused. See [operator instructions](docs/OPERATIONS.md).

## Real LLM Validation

BehaviourLens ran the production Ollama adapter and LangGraph against `qwen3:1.7b` on an 11th-generation Core i3 laptop. This single-probe smoke test verified the end-to-end path. Its scope is too narrow to estimate real-model detection accuracy.

| Metric | Result |
| --- | --- |
| Successful inference calls | 99/100 |
| Baseline instruction adherence | 39/39 successful responses |
| Unchanged control | 20/20 instruction checks passed. Overall result was inconclusive due to latency variability. |
| Injected refusal | Confirmed through a separate 20-call LangGraph confirmation batch |
| Warm median latency | 734 ms |
| Warm p95 latency | 2.19 seconds |
| Successful cold start | 43.7 seconds |
| API charges | $0 |

[Smoke-test report and reproduction commands](docs/QWEN3_LAPTOP_SMOKE.md) · [Raw experiment evidence](docs/live-validation/qwen3-laptop-smoke.jsonl) · [Live validation report](docs/LIVE_MODEL_VALIDATION.md)

In a separate subtle-drift experiment, instruction adherence fell from 20/20 in the unchanged control to 15/20 after the wrapper added a trailing period to a subset of responses. The corrected result was inconclusive, so the graph did not dispatch confirmation. [Subtle-drift results and limits](docs/LIVE_MODEL_VALIDATION.md#qwen3-subtle-punctuation-experiment)

A preregistered follow-up on Qwen3 used the sensitivity profile with 40 blocks per panel. It confirmed a 25-point decrease on 80 monitoring calls and an 18.75-point decrease on 80 independent confirmation calls. The unchanged control raised an operational latency alert with no behavioral drift. Fixed and adaptive replays were inconclusive. Gemini Flash-Lite and the pinned OpenRouter Liquid free route also returned successful connection responses. [Actual inference and limitations](docs/LIVE_MODEL_VALIDATION.md)

The published simulator benchmarks are historical synthetic evidence. Mocked provider integrations test adapter and workflow behavior. Actual Ollama inference is recorded separately. [Historical results and current test coverage](docs/VALIDATION_REPORT.md)

## Native development

Use uv and Node 24. Run these in the repository root, generating .env once as above.

```sh
uv sync --locked
uv run alembic upgrade head
uv run uvicorn api:app --host 127.0.0.1
```

In another terminal run the web client.

```sh
cd web
npm ci
npm run build
npm start
```

With DATABASE_URL and REDIS_URL unset the API uses local SQLite and a single in-process scheduler. Use only one API process in that mode. Compose runs PostgreSQL, Redis, a separate worker and Beat. Start from the repository root so environment and checkpoint files resolve correctly.

## Verification

The latest backend run passed **45 tests** with **89.63% runtime coverage** and **81.85% combined coverage**, measured across statements and branches. Chromium verified the incident workflow and all 13 views. [Test and coverage reports](docs/VALIDATION_REPORT.md#current-verification)

```sh
uv run pytest -q
uv run ruff check .
uv run mypy detector.py
uv run python benchmark.py
docker compose run --rm --no-deps api python smoke.py
```

Run smoke.py against a disposable development stack with a worker. It intentionally creates a separate simulator project and triggers a scheduler sweep. For Playwright stop any listeners on 3000 and 8000, then run npm run build, npx playwright install chromium and npx playwright test inside web. The browser suite uses its own SQLite database.

## Scope

The default semantic evaluator uses lexical overlap. For local embedding-based scoring install the embeddings extra and set BL_ENCODER to an existing local Sentence Transformers model directory before collecting a new baseline. The optional encoder is not bundled. Vector search is unnecessary for within-probe comparisons.

The deployment is intended for trusted local operators. Read the [threat model](docs/THREAT_MODEL.md) before connecting providers. See [design](docs/SYSTEM_DESIGN.md), [methodology](docs/EVALUATION_METHODOLOGY.md), [measured results](docs/results.json), [progress and limitations](docs/ROADMAP.md), and [original requirements](docs/SPECIFICATION.md).

See the [validation report](docs/VALIDATION_REPORT.md) for measured accuracy, failures and coverage. See [statistical validation](docs/STATISTICAL_VALIDATION.md) for the versioned detector, reproducible split benchmark and operating limits. See [provider compatibility](docs/PROVIDER_VALIDATION.md) for live-model assumptions.

See the [engineering decision book](docs/SYSTEM_DESIGN_DECISIONS.md), [design diagrams](docs/HIGH_LEVEL_DESIGN.md), [interview guide](docs/INTERVIEW_GUIDE.md), and [final engineering report](docs/FINAL_ENGINEERING_REPORT.md).

The independent audit rated BehaviourLens a **functional prototype**. Native PostgreSQL migration, RLS, restart and backup/restore passed on the audit host. The production deployment gate remains open because the Compose build/start and distributed recovery drills were blocked. [Final audit and readiness gates](docs/VALIDATION_AUDIT_REPORT.md)

For zero-spend provider experiments, see [live model validation](docs/LIVE_MODEL_VALIDATION.md) and the [campaign methodology](docs/LIVE_EXPERIMENT_METHODOLOGY.md). The existing simulator workflow does not require provider credentials.

MIT licensed.

## Simulator screenshots

The [overview](docs/overview.png) and [investigation evidence](docs/evidence.png) were captured during the Chromium test. Values vary across runs.

![Simulator overview showing JSON degradation](docs/overview.png)
