# Statistical validation

Version family-block-v1 tests behavior and log latency separately by probe family. A block contains two interleaved sweeps across the probes in that family. It contributes one observation, regardless of how many calls it contains. Missing responses discard the whole family block, and a per-family error rate above 20% causes an operational outcome. Median log latency limits the influence of isolated latency spikes. Semantic probes combine a deterministic pass with a continuous similarity score. Other probes retain their existing validators.

A reference contains two separately collected and stored batches. Screening always uses the first. Confirmation uses fresh calls and the second reference batch. The two rounds must agree on the family, metric and direction. No p-values are multiplied. Both sets of reference blocks are reused across checks. Under calibrated marginal tests, the union bound controls the probability of any false screen over 20 checks without assuming those checks are independent. An exhausted reference returns INCONCLUSIVE and requires a new baseline under stable conditions. Refreshing references repeatedly creates new testing families and does not provide a lifetime guarantee.

Welch tests use a variance floor, Bonferroni correction across the family/metric hypotheses, and a screening allowance of 0.05 divided over 20 looks. Tests report marginal 95% intervals and simultaneous decision intervals. A healthy decision requires enough complete blocks and bounds that rule out a predefined substantial effect. A failure to confirm or an inadequate budget yields INCONCLUSIVE. Limited-budget plans can collect fewer blocks than the power estimate recommends. Set BL_ADAPTIVE_SAMPLING=1 to enable variance-based planning. The deployment default uses fixed sizing because it tied adaptive confirmation on validation accuracy with fewer calls. With adaptive sizing enabled, the planner targets 90% approximate power for a 0.40 change in family score using the screening baseline variance, reference sample size and multiplicity-adjusted critical value. High variance can make the target unattainable at the maximum sample size. The planner also respects per-run call and cost limits. No monitoring responses are inspected to decide whether to extend that monitoring batch.

Category effect floors are versioned in reliability.py. They encode materiality assumptions for each probe family. Weak signals can still escape detection when drift is concentrated in one probe. Baseline revisions created before this policy have a different measurement fingerprint and require re-collection. Block inference handles correlation within blocks and assumes sufficiently independent blocks. Cache effects, bursts spanning several blocks, shared prompts, and reference contamination can invalidate nominal coverage. Latency-only replicated changes and severe provider errors are operational. Gradual and abrupt labels are descriptive summaries of confirmed family histories, with an undetermined label when history is sparse. The trend label does not grant another opportunity to trigger an incident.

## Reproduction

```sh
uv run python validate.py calibration
uv run python validate.py validation
uv run python freeze_selection.py
uv run python validate.py test
uv run python summarize_tradeoffs.py
uv run --with matplotlib==3.11.2 python plot_validation.py test
```

The archived [frozen sources](validation/frozen) reproduce the published split and selection byte for byte. Copy the two files into a scratch directory, remove the .snapshot suffixes, and run the saved validate.py with the repository Python environment. Copy freeze_selection.py into the same directory to reproduce selection. Use an empty results directory for a fresh reproduction. The maintained runner also supports new experiments; do not use the historical held-out seeds to tune future policy.

Each episode has up to 20 checks using matched random streams across ablations. Seeds and truth stay inside the harness. The primary cohort includes substantial shifts and negative controls. The all-shift cohort also includes subtle and gradual shifts. Both are published. A false alarm before the known onset counts as a false alarm and a missed positive. Negative controls include within-block correlation, heavy-tailed latency, missing blocks, latency degradation and outages. The harness models observations at the probe-score level. An independent semantic model check requires a downloaded local Sentence Transformers model.

The JSONL files contain per-episode outcomes and counts, JSON files include confusion matrices and episode-level intervals, and CSVs contain precision-recall points. Curves are descriptive ranking curves on recorded episodes. They do not replay how a different threshold would change sampling, spend or stop time. Precision depends on this experiment's prevalence. All API spend is simulated at zero. The estimated price uses 150 tokens per observation and USD 1 per million tokens.

## Operational settings

Daily project limits default to 30,000 calls and USD 10 in reserved estimated spend. Set BL_DAILY_CALLS and BL_DAILY_MICROUSD on every API and worker process. The reservation commits with the batch record. Ambiguous upstream calls consume their reservation and are not automatically repeated. Application-scoped authorization separates public queries. The database role still has access to all projects.

Signed HTTPS webhook alerts use an outbox and up to six delivery attempts. Use a shared signing key of at least 32 characters. The receiver verifies HMAC-SHA256 over the exact request bytes prefixed by the decimal timestamp, a period, the Idempotency-Key, and a second period. Compare signatures in constant time, allow a small clock skew, and atomically deduplicate the event ID for at least the retry lifetime. Transport is at least once. Set BL_AUDIT_RETENTION_DAYS to retain audit entries, benchmark snapshots and resolved outbox records for a different period. The default is 90 days. Revision 003 archives completed monitoring batches and preserves linked evidence. Raw evidence deletion and checkpoint retention require a separate policy. /diagnostics reports scoped queue and reservation counts. /history/{kind} uses project-scoped cursor pagination. /state preserves the existing recent-history interface.

