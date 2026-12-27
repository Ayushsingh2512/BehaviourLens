# Build BehaviourLens — AI Behavioral Drift Detection Platform

Act as a senior AI infrastructure engineer, full-stack developer, system architect, security engineer and QA engineer.

Build BehaviourLens from scratch as a production-minded, open-source AI infrastructure product. Do not reuse the previous Claude-generated prototype.

## 1. Project objective

BehaviourLens detects unexpected changes in LLM behavior through controlled probes, behavioral fingerprints, statistical analysis and adaptive investigations.

It should identify changes in:
- Instruction following.
- Structured output reliability.
- Reasoning accuracy.
- Refusal patterns.
- Semantic consistency.
- Response formatting and tone.
- Groundedness.
- Token consumption and latency.

Distinguish genuine behavioral drift from ordinary stochastic variation, infrastructure failures and configuration changes.

Do not claim that behavioral drift conclusively proves a provider changed its underlying model.

## 2. Technology stack

Backend:
- Python
- FastAPI
- Pydantic v2
- PostgreSQL
- SQLAlchemy and Alembic
- Redis
- Celery and Celery Beat

AI and statistical engineering:
- LangGraph
- NumPy and SciPy
- Sentence Transformers
- pgvector, where justified
- Fisher's exact test
- Kolmogorov–Smirnov test
- Jensen–Shannon divergence
- Bootstrapping and permutation testing
- Benjamini–Hochberg correction

Frontend:
- Next.js
- TypeScript
- Tailwind CSS
- shadcn/ui
- Recharts

Infrastructure and quality:
- Docker and Docker Compose
- GitHub Actions
- Pytest
- Playwright
- Ruff
- mypy
- OpenTelemetry
- Prometheus-compatible metrics

Use current compatible dependencies and lock their versions.

## 3. System architecture

Use a modular monolith with independently running API, worker and scheduler processes.

Implement these components:
1. Provider adapter layer.
2. Probe execution engine.
3. Behavioral feature extraction engine.
4. Versioned baseline management.
5. Statistical drift detection engine.
6. LangGraph investigation orchestrator.
7. Incident management system.
8. Notification and webhook dispatcher.
9. Scheduling and budget management.
10. Evaluation and benchmarking framework.
11. Full-stack monitoring dashboard.

Maintain clear module boundaries and design interfaces that allow components to evolve independently.

Avoid unnecessary microservices, Kubernetes or Kafka for the initial release.

## 4. LLM provider integrations

Implement a common provider interface supporting:
- OpenAI.
- Google Gemini.
- Anthropic Claude.
- Groq.
- OpenRouter.
- Ollama.
- OpenAI-compatible endpoints.
- Built-in offline simulator.

Implement capability discovery, timeout handling, retry policies, concurrency limits, rate limiting, circuit breakers and token/cost tracking.

Do not require paid API keys to run the application locally.

## 5. Behavioral probes

Create at least 24 initial probes across multiple behavioral categories.

Each probe must support:
- Unique identifier.
- Versioned prompt.
- Expected behavior.
- Deterministic or explicitly validated evaluator.
- Configurable repetitions.
- Timeout and token limits.
- Behavioral category.
- Reproducible configuration hash.

Support custom probe creation, YAML/JSON imports, probe suite versioning and scheduled execution.

## 6. Statistical detection

Build behavioral reference profiles from multiple observations rather than individual responses.

Implement:
- Effect size calculations.
- Statistical significance testing.
- Multiple comparison correction.
- Confidence intervals.
- Minimum sample requirements.
- Independent confirmation observations.
- Missing-data handling.
- Configuration compatibility checks.
- Gradual and sudden drift analysis.

Use the following investigation statuses:
- HEALTHY
- CANDIDATE
- CONFIRMED
- INCONCLUSIVE
- OPERATIONAL_DEGRADATION
- CONFIG_CHANGED

Do not report arbitrary behavioral similarity percentages as probabilities of a model replacement.

## 7. Meaningful LangGraph integration

Build a durable, stateful investigation workflow:

Monitor → Compare against baseline → Detect candidate drift → Check evidence quality → Check remaining budget → Select targeted confirmation probes → Execute independent confirmation → Classify observed change → Create incident → Generate evidence-backed report → Notify operator.

Implement:
- Conditional graph routing.
- Typed graph state.
- Durable PostgreSQL checkpointing.
- Resume after interruption.
- Idempotent actions.
- Bounded investigation rounds.
- Budget enforcement across the entire investigation.
- Explicit failure and inconclusive paths.

LangGraph must perform meaningful adaptive orchestration, not merely wrap ordinary sequential functions.

Statistical evidence must remain the authority for detection decisions. Optional LLM-generated explanations cannot override the detector.

## 8. Frontend

Build a premium AI infrastructure observability dashboard with a distinct visual identity.

Use a dark graphite interface with restrained blue and teal accents, high-quality typography, accessible charts and responsive layouts.

Required pages:
- Overview dashboard.
- Monitored models.
- Provider configuration.
- Behavioral fingerprint explorer.
- Probe suite management.
- Baseline management.
- Drift analytics.
- Investigation workflow visualization.
- Incident explorer.
- Run history.
- Evaluation benchmarks.
- Cost and token analytics.
- Settings and alert configuration.

The dashboard should visualize baseline versus current behavior, historical trends, incident timelines, affected probe families, statistical evidence and LangGraph investigation progress.

All functionality must connect to the real backend. Do not build static mock dashboards or nonfunctional buttons.

## 9. Simulator and evaluation

Build an offline simulator supporting controlled behavioral interventions:
- Stable behavior with random variation.
- Increased refusal rates.
- JSON formatting degradation.
- Reasoning degradation.
- Semantic shifts.
- Gradual drift.
- Latency degradation.
- Provider outages.
- Recovery to original behavior.

Keep simulator ground-truth labels hidden from the detector.

Build reproducible evaluation experiments measuring:
- Precision.
- Recall.
- F1 score.
- False positive rate.
- Detection delay.
- Inconclusive rate.
- Detection performance by behavioral category.
- Monitoring and investigation costs.

Compare simple thresholds against statistical detection and adaptive confirmation.

Separate calibration scenarios from held-out evaluations.

Never invent benchmark results.

## 10. Security and reliability

Implement:
- Authentication and authorization.
- Project-level resource isolation.
- Secure credential storage.
- Secret redaction.
- SSRF protection for custom endpoints.
- API rate limiting.
- Request and spending budgets.
- Input validation.
- Audit logs.
- Notification deduplication.
- Database transactions.
- Idempotent background jobs.
- Worker failure recovery.
- Health and readiness endpoints.

Do not expose API keys through logs, frontend responses or committed files.

## 11. Repository preparation

Initialize the repository as behaviourlens.

Before implementation, create:
- README.md
- AGENTS.md
- docs/PRD.md
- docs/ARCHITECTURE.md
- docs/SYSTEM_DESIGN.md
- docs/DATABASE_SCHEMA.md
- docs/ROADMAP.md
- docs/THREAT_MODEL.md
- docs/EVALUATION_METHODOLOGY.md
- Architectural decision records.
- .env.example
- Docker Compose configuration.
- GitHub Actions workflows.

Documentation must evolve alongside the implementation.

## 12. Implementation sequence

Phase 1: Repository foundation, database and offline simulator.

Phase 2: Provider adapters, probe engine and baseline management.

Phase 3: Statistical detection and evaluation engine.

Phase 4: LangGraph, scheduling, incidents, alerting and recovery.

Phase 5: Complete frontend and live backend integration.

Phase 6: Security, observability, testing and performance verification.

Phase 7: Deployment readiness, actual benchmarks, README and demo preparation.

Complete a working end-to-end vertical slice early, then expand functionality incrementally.

## 13. Engineering instructions

- Inspect the current workspace before modifying files.
- Start implementation immediately after preparing the essential architecture.
- Do not stop after generating a roadmap.
- Do not wait for approval after every milestone.
- Resolve ordinary technical decisions independently.
- Run tests after each meaningful change.
- Fix failing tests rather than removing them.
- Avoid placeholder implementations in core features.
- Verify database migrations and Docker builds through actual execution.
- Ensure the frontend production build succeeds.
- Test complete user workflows using Playwright.
- Use the simulator for offline development when external credentials are unavailable.
- Never confuse simulated results with live-provider results.
- Track progress and remaining tasks in the repository.
- Document any deviations from the original design.

Use the attached complete project specification as the detailed requirements document, replacing every project-name reference with BehaviourLens.

## 14. Final acceptance criteria

The completed project must demonstrate:

A user registers an endpoint, creates or selects a probe suite, collects a behavioral baseline, schedules monitoring, introduces a controlled behavioral change, observes candidate drift, sees LangGraph independently investigate the anomaly, and receives a confirmed incident containing reproducible statistical evidence.

This workflow must be accessible through a functional web dashboard and executable locally without paid API credentials.

Build BehaviourLens to the standard of a serious open-source AI infrastructure project, not a basic student chatbot or a visually polished prototype.

Begin now.