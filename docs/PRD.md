# Product requirements

## Operator outcome

An operator needs to know whether an endpoint has started answering differently, which probe families changed, and whether independent observations support that conclusion. Downtime, latency, incompatible settings and inadequate samples need their own outcomes. A model swap is never inferred from a score.

## Core workflow

Register an approved model endpoint. Select or import a versioned suite. Collect repeated observations and choose a healthy reference. Set a monitoring interval. A candidate should preserve its initial evidence, reserve remaining budget and investigate only affected probes. A confirmed incident must expose the originating configuration, measurement batches, effect sizes, adjusted tests, timestamps and resolution state.

## Acceptance checks

- The simulator works without keys and exposes stable, refusal, malformed JSON, reasoning, semantics, gradual, latency, outage and recovery controls.
- Operators can run a check immediately or on schedule and can pause future checks.
- A dashboard viewer cannot mutate the project. Other projects cannot retrieve an observation batch by guessed ID.
- Replay after interruption reuses committed observations. Confirmation cannot exceed the configured observation cap.
- The evaluation page runs real experiments and separates simulator measurements from provider claims.
- The reference walkthrough, statistical caveats and known limitations ship with the repository.

The full original requirements are in SPECIFICATION.md.
