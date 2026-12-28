# Performance report

The audit host is an 11th-generation Intel Core i3-1115G4 with four logical processors and 7.7 GB usable RAM on Windows. Qwen3 runs locally on CPU. SQLite simulator throughput, Ollama inference and remote provider timings measure different work.

| Workload | Evidence |
| --- | --- |
| Historical local API plus simulator queue | The 120-second run served 211 HTTP 200s, with database-backed simulator investigations. p95 was 102 ms. [Native stress result](live-validation/native-stress.json) |
| First Qwen3 smoke | 99/100 successful. Successful-call median 734 ms, p95 2.19 s and one cold start 43.7 s. [Smoke evidence](QWEN3_LAPTOP_SMOKE.md) |
| Qwen3 subtle run | 77/80 successful. Median 829 ms and p95 2.14 s. [Per-window results](live-validation/qwen3-subtle-fixed-validation.jsonl) |

| Native sustained simulator load | Lower | Higher |
| --- | ---: | ---: |
| Wall time | 185.75 s | 180.20 s |
| Offered / accepted requests per second | 1.27 / 1.27 | 4.99 / 3.39 |
| HTTP 200 / 429 / transport error | 236 / 0 / 0 | 611 / 287 / 2 |
| Accepted p50 / p95 / p99 | 49 / 903 / 1,861 ms | 102 / 750 / 3,647 ms |
| Simulator confirmations | 6/6 | 6/6 |
| Queue wait p95 | 23.16 s | 16.18 s |
| API CPU seconds during window | 10.67 s | 18.14 s |

The higher setting reached the process limiter, with 287 rate-limited responses and two transport errors. Heavy host contention also affected observed tail latency. Measurements predate the read-only polling fix found during browser testing. They describe the native SQLite simulator and do not establish capacity for PostgreSQL, multiple workers or actual model throughput. CPU and working-set samples describe the API process. The production acceptance test needs the intended traffic mix, connection pool measurement, error budgets, concurrency and recovery objectives. [Lower load](audit-evidence/final-load-lower.json) · [Higher load](audit-evidence/final-load-higher.json)

```powershell
uv run python stress_check.py --seconds 180 --readers 1 --interval 0.53 --port 18741
uv run python stress_check.py --seconds 180 --readers 4 --interval 0.53 --port 18742
```
