# Preregistered Qwen3 follow-up

Use fresh `qwen3:1.7b` calls with the previously observed laptop settings, the instruction-only suite and the unchanged sensitivity profile. Collect 40 blocks with two calls each in both reference panels, one unchanged monitoring window, one intervention window and one recovery window. The graph can trigger a separate confirmation window. An independently seeded wrapper appends one period to each selected response with probability 0.25. A fully adherent reference gives a nominal 25-point drop. The design examines a material change that earlier data suggested and uses the new calls for the follow-up. Preserve every outcome.

Power estimates use an independent Welch approximation. They assume independent blocks, two Bernoulli responses within each block, a variance floor, and fixed underlying rates. The protocol targets at least 80% power under the preregistered perfect-adherence primary assumption. Lower adherence or correlated behavior can violate that assumption. The power calculation concerns a single intervention, not the precision or false-positive rate of deployment. No profile threshold or held-out simulator record is changed.

Use the first 10 complete planned blocks for an equal-horizon fixed comparison. For adaptive replay, derive the monitoring block count using only its fixed-size reference prefix and `desired_blocks`, then use that many planned blocks from the collected windows. The sensitivity profile uses all 40 planned blocks. Label downsampled outcomes as paired replay rather than fresh profile-specific incidents. Replayed confirmation is available only where an actual independent batch was collected.

```powershell
uv run python audit/subtle_power.py
uv run python -m live_eval run --config config/qwen3-powered-audit.json --provider Ollama --model qwen3:1.7b --profile sensitivity --split test --ledger .live-eval/qwen3-power-quota.db --output docs/audit-evidence
```
