# Qwen3 1.7B local smoke test

BehaviourLens ran `qwen3:1.7b` through the production Ollama adapter and LangGraph on an Intel Core i3-1115G4 laptop with 7.7 GB usable RAM. The fixed-profile calibration used one instruction probe, answer-only generation, and a 1,024-token context. The settings are part of the campaign fingerprint. The dashboard API returned the completed campaign and one incident from an isolated SQLite database. Ollama used the CPU and no paid API calls were made.

| Phase | Successful calls | Instruction validator passes | Graph outcome |
| --- | ---: | ---: | --- |
| First reference panel | 19/20 | 19/19 | Healthy baseline |
| Independent reference panel | 20/20 | 20/20 | Healthy baseline |
| Stable control | 20/20 | 20/20 | Inconclusive |
| Controlled refusals | 20/20 | 0/20 | Candidate |
| Independent confirmation | 20/20 | 0/20 | Confirmed |

Campaign calls totaled 99/100 successful with 2,376 input and 297 output tokens reported. Median inference latency was 734 ms and p95 was 2.19 s across successful campaign calls. Confirmation finished 28.27 s after the first call in the monitored refusal run. A separate cold-start instruction probe passed in 43.72 s. The initial default inference probe and a separate default-settings diagnostic timed out. A separate answer-only JSON diagnostic returned the correct object inside Markdown fences, which the strict JSON validator would reject.

The refusal wrapper replaced the genuine model response after inference. The independent comparison measured a 100-percentage-point instruction pass-rate drop, with corrected q = 5.38 × 10⁻²⁵ and 10 complete reference and 10 complete confirmation blocks. The stable control showed no behavioral change, and its latency interval still included a material effect. One calibration episode per scenario cannot establish detection accuracy or rank profiles.

## Reproduce on Windows

Run from the repository root with the local Ollama model already installed. If the model is cold, allow a warm-up request before starting the campaign. The command below isolates database and checkpoint state from the main application.

```powershell
New-Item -ItemType Directory -Force .live-eval | Out-Null
$env:DATABASE_URL = 'sqlite:///.live-eval/qwen3-local-app.db'
$env:BL_CHECKPOINT = '.live-eval/qwen3-local-graph.db'
$env:OLLAMA_BASE_URL = 'http://127.0.0.1:11434'
uv run alembic upgrade head
$warmup = @{ model = 'qwen3:1.7b'; stream = $false; think = $false; options = @{ num_ctx = 1024; num_predict = 64; temperature = 0.2 }; messages = @(@{ role = 'user'; content = 'Return only the uppercase spelling of lemon.' }) }
Invoke-RestMethod "$env:OLLAMA_BASE_URL/api/chat" -Method Post -ContentType 'application/json' -Body ($warmup | ConvertTo-Json -Depth 5) -TimeoutSec 60 | Out-Null
uv run python -m live_eval run --config config/qwen3-laptop-smoke.json --provider Ollama --model qwen3:1.7b --profile fixed --split calibration --ledger .live-eval/qwen3-local-quota.db --output .live-eval/qwen3-results
```

[Campaign summary](live-validation/qwen3-laptop-smoke.json) · [Per-window evidence](live-validation/qwen3-laptop-smoke.jsonl)
