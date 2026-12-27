# Measurement and evaluation

For release-current behavior and measured results, see [the engineering report](FINAL_ENGINEERING_REPORT.md) and [the decision book](SYSTEM_DESIGN_DECISIONS.md).

Each probe has a fixed, versioned prompt, expected response, evaluator and generation bounds. Exact match trims the response. JSON compares canonicalized values. Refusal and politeness use explicit English phrase checks. The semantic probe compares the response with a reference using token-set Jaccard or an optional local sentence encoder. These are constrained behavioral proxies, not general assessments of truth or safety.

## Decision rule

Compare groups within a probe. Require 12 valid observations per group. Binary pass, refusal and politeness indicators use two-sided Fisher exact tests and Jensen–Shannon divergence in bits. Numeric measurements use two-sample KS tests. A run corrects all p values in its comparison using Benjamini–Hochberg at 0.05. A signal must also exceed a feature-specific absolute effect floor defined in detector.py. Report raw differences of means, 1,000 percentile bootstrap resamples and a 999-shuffle permutation test with a plus-one adjustment. Intervals are descriptive and unadjusted. They are not decision thresholds.

Targeted confirmation tests new samples against the same reference, correcting over the selected family of hypotheses. The two rounds share baseline uncertainty. Their p values should not be multiplied. The trend label uses a regression on up to six recent pass rates and a last-step threshold. It is descriptive. Sparse history and correlated repeats limit interpretation.

## Experiment

Run uv run python benchmark.py. The checked-in results use five replicates for each of nine scenarios in each split. The dashboard uses two for faster interactive runs. Each replicate uses a seven-probe subset with 18 repetitions per probe. Calibration starts at seed 77 and held-out at 10309. Splits share intervention mechanisms. Results measure generalization across random draws only. Ground truth labels stay in the harness.

Stable, recovery, outage and latency are negative cases for behavioral incidents. Refusal, JSON, reasoning, semantic and gradual are positive. Gradual increases over at most five monitoring windows. Delay counts extra windows after onset among detected positives. Costs are observation counts after the common baseline. Simulated USD is zero. Precision, recall, F1 and false-positive rate use zero for empty denominators, so category-level metrics with no relevant class are undefined in practice.

## Observed held-out results

| Decision | Precision | Recall | F1 | False positive rate | Mean delay | Monitor calls | Confirmation calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Absolute pass-rate change ≥ 0.15 | 1.00 | 1.00 | 1.00 | 0 | 0.12 | 6048 | 0 |
| Statistical candidate | 0.83 | 1.00 | 0.91 | 0.25 | 0.44 | 7056 | 0 |
| Adaptive confirmation | 1.00 | 1.00 | 1.00 | 0 | 0.52 | 7308 | 1548 |

All 45 held-out trials per method had a final decision. The statistical candidate rule counts latency shifts as positive candidates. The adaptive method classifies those as operational. The simple threshold tied adaptive F1 and used fewer calls on these large synthetic shifts. This experiment provides no evidence of superiority on live traffic. Evaluate subtler changes, baseline contamination, dependence, mixed failures and real operator-labeled incidents before setting production thresholds.
