# Scalability analysis

The principal workload units are endpoint schedules, provider calls, measured blocks and queued alerts. At one core suite look the default requests 560 calls. The two default reference panels total 1,120. An opt-in sensitive profile targets 40 blocks per family and can use 2,240 calls per full screening window and 4,480 for its reference. A smaller budget can reduce the plan and leave evidence inconclusive.

A full live reference with one probe per family requires 280 calls at fixed sizing or 1,120 under sensitivity. These counts are independent of network latency and exceed some no-purchase daily quotas. See [live experiment methodology](LIVE_EXPERIMENT_METHODOLOGY.md).

Queue wait includes Beat's sweep interval, Redis delivery, worker availability and the time other provider tasks occupy a process. Application CPU depends on embedding model and statistical work. Provider latency can dominate when real requests are enabled. Track accepted HTTP throughput separately from 429 responses. Memory, PostgreSQL connection count, lease expiry, persisted reservations and backlog age set practical worker bounds.

Prior measured native tests completed 345 requests at 1.91 requests/s with 31 ms p95. The 90-second overload check offered 17.77 requests/s with 1,244 rate-limit responses. See [results](validation/load.json) and [steady load](validation/load-steady.json). These are local HTTP paths and exclude paid provider service latency. Final engineering measurements are in [the report](FINAL_ENGINEERING_REPORT.md).

Scale worker processes within a measured database and provider envelope. Coordinate provider concurrency across workers before raising replica count. Avoid multiplying fixed-window ingress thresholds across API workers when enforcing a shared limit. Redis jobs are hints and SQL is the source of due schedules. Tune independent indexes and batch sizes before adding a queue platform. Do not assume horizontal throughput scales linearly.
