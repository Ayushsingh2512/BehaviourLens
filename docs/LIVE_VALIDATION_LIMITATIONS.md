# Live validation limitations

This harness cannot infer an account's billing state, effective eligibility or free remaining credits from the existence of a valid API key. Account evidence must be recent and independently checked. A local byte-based token reservation is padded but is not a provider tokenizer or a replacement for billing enforcement. An operator enabling billing or modifying credits while a campaign runs changes the safety assumptions. Keep credentials dedicated to a no-overage campaign and use one ledger for all BehaviourLens callers.

The screening and confirmation panels share provider conditions even when they use independent calls and baseline panels. A pinned route can still change infrastructure or unpublished model revision. Returned identifiers and latency are limited to upstream observability. These experiments cannot establish that BehaviourLens detects natural, unannounced commercial model changes.

A 10-block fixed profile with one probe per category still needs 280 reference calls by default. The 40-block sensitivity profile needs 1,120. Some daily caps cannot fit both independent panels. A campaign with an insufficient cap is underpowered before inference. More traffic can raise estimator power but does not guarantee sensitivity under correlated calls or noisy baselines. Statistical results describe the measured scope only.

The project retains earlier synthetic results in [the engineering report](FINAL_ENGINEERING_REPORT.md). Synthetic intervention figures, experimental proxy outcomes and live unchanged inference must remain separate. A native dashboard or local simulator check is not evidence of cloud production readiness.
