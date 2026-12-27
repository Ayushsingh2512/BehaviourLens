# Execution and evidence

For release-current behavior and measured results, see [the engineering report](FINAL_ENGINEERING_REPORT.md) and [the decision book](SYSTEM_DESIGN_DECISIONS.md).

An endpoint freezes its model, provider, price assumptions and per-investigation limits. Runs capture a copy of this configuration and a suite revision. A SHA-256 digest covers ordered probe definitions, provider, endpoint URL, model, semantic evaluator and extractor revision. The simulator intervention and seed are intentionally excluded. The detector receives rows of numeric features and a compatibility decision. Simulator controls never enter the tests.

## State transitions

- Monitor claims a run using a database lease, reserves its initial batch and gathers observations. A mismatched reference ends in CONFIG_CHANGED without contacting the endpoint.
- Compare evaluates data quality and tests. No signal leads to HEALTHY if all groups are adequate. Too few observations lead to INCONCLUSIVE. More than 20 percent missing responses or an empty observation set indicates OPERATIONAL_DEGRADATION.
- Candidate evidence persists before the quality and budget checks. More than 10 percent missing observations block confirmation. The selector orders signals by adjusted significance and picks whole probes that fit.
- Confirm collects fresh observations for selected probes. Classification requires the same probe and feature with a material effect in the same direction. Latency alone yields OPERATIONAL_DEGRADATION. Unreplicated signals yield INCONCLUSIVE.
- The graph allows one confirmation round. CONFIRMED creates an incident with a deterministic ID. Report records the status and candidate families. Notification always leaves the incident available locally. A configured webhook receives only the run ID and summary.

The trace on the run records executed nodes. LangGraph persists the control state independently from SQL observation batches. On recovery the graph resumes its next pending node. Batch reservations prevent repeat inference when a worker dies between transmission and persistence. See OPERATIONS.md for this failure case.

## Budgets

For the initial and confirmation plans together the engine caps observations by count and estimates maximum spend using UTF-8 prompt bytes, 128 tokens of overhead, the completion limit and operator-supplied upper USD per million tokens. Connect failures may be retried once before dispatch. Response-reported token totals drive usage estimates. Provider-specific fees and unreported hidden tokens can exceed this estimate. Configure provider-side limits before live use. Schedules apply limits independently per investigation.
