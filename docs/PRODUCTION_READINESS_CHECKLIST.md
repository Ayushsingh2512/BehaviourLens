# Production readiness checklist

## Acceptance criteria

| Verdict | Required evidence |
| --- | --- |
| NOT FUNCTIONAL | A normal baseline-to-monitor lifecycle cannot produce a valid persisted outcome. |
| FUNCTIONAL PROTOTYPE | A reproducible lifecycle works. Detection validity, operations or deployment still have material gaps. |
| VALIDATED MVP | Representative intended use cases pass independently measured acceptance thresholds, and access, data integrity and failure behavior are verified for the narrow deployment scope. |
| PRODUCTION CANDIDATE | The validated MVP also passes fresh builds, isolated deployment, full failure drills, hardened privilege boundaries and representative capacity testing. |
| PRODUCTION READY | The candidate has environment-specific observability, verified backups and restores, operating limits and recovery objectives, with no unresolved critical or major acceptance failures. |

## Release gates

| Gate | Status | Acceptance |
| --- | --- | --- |
| End-to-end simulator and local model | VERIFIED | Independent reference and confirmation phases, correct gating and retained evidence. |
| Remote inference and zero paid spend | PARTIALLY VERIFIED | Gemini and pinned Liquid connections were measured after account confirmation. Independent monitoring and incident evidence across both providers require more quota-qualified data. |
| Sensitivity and false-alarm targets | PARTIALLY VERIFIED | Simulator recounting checks the measured values. Deployment false-positive uncertainty and heterogeneous live outcomes remain open. |
| User-facing web lifecycle | PARTIALLY VERIFIED | Navigation and representative flows are exercised. Full accessibility, permission and component behavior coverage remains open. |
| Database migrations, isolation and recovery | PARTIALLY VERIFIED | Evidence ranges from integration tests through the native PostgreSQL audit. The production role topology remains a separate acceptance requirement. |
| Docker builds, Compose and distributed recovery | BLOCKED | Require two fresh production images, PostgreSQL/Redis/Celery services with healthy readiness, and repeatable scoped fault drills. |
| Clean dependency installation | PARTIALLY VERIFIED | Locked Python installation succeeded in a clean environment. Isolated npm installation attempts stalled. The frontend production build and browser tests used dependencies already installed. |
| Representative scalability | PARTIALLY VERIFIED | Native local throughput and request limiting measured. Production capacity and database pool saturation remain open. |
| Meaningful combined backend coverage | PARTIALLY VERIFIED | Keep statement/branch coverage and critical paths visible. The threshold is 85% for the combined scope. |
| Continuous security review and deployment controls | PARTIALLY VERIFIED | Require current locked-dependency and image scans, operator credentials, tenant roles, outbound policy, signed receiver deduplication and production alerting. |

**Verdict: FUNCTIONAL PROTOTYPE.** Use controlled local evaluation. Defer production deployment until the operating, accuracy and distributed recovery gates pass.
