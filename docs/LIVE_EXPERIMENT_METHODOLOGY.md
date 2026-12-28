# Live experiment methodology

## Eligibility and execution

The campaign CLI reloads local environment values on each invocation. It uses read-only authenticated catalogs. Remote dispatch is fail-closed unless the operator supplies current model-specific evidence that the account cannot charge beyond its free quota or trial. The local configuration is ignored by Git. Never place secrets or account identifiers in the account evidence string. Provider billing enforcement is the primary zero-spend boundary. The in-process bridge also checks rolling minute and UTC-day reservations in a persistent SQL ledger. Each attempt is reserved before dispatch and ambiguous attempts are retained. HTTP 429 pauses the provider and honors Retry-After when supplied. A paused or partial batch is excluded from benchmark outcomes and kept as incomplete. A resume can spend a new look and does not repeat completed phases. The paused attempt still counts toward quota. Use a single shared ledger for each project and provider set.

The CLI invokes the production queue and LangGraph investigation functions. Campaign runs are reserved for the CLI transport and are skipped by the scheduler. The same provider adapter parses model responses and passes them to production validators. The graph compares complete blocks and creates independent confirmation only when statistical and budget gates pass. An experiment cannot produce a confirmation when its measurements show quota or routing problems. Experimental incidents remain local and do not dispatch configured webhooks.

The fixed, sensitivity and optional adaptive ablation profiles use separate campaign IDs, provider fingerprints, immutable suites, and two baseline panels. Initial baselines are new for each split. Matrix subsets use one probe per selected family by default to reduce call requirements. They are different from the original 28-probe synthetic benchmark. Use --profile adaptive to evaluate the existing variance-based sampler against fixed and sensitivity with the same recipe. The original simulator comparison favored fixed sizing on cost at tied accuracy. No live efficiency conclusion is available until qualified inference runs. Screening is group-based and look-limited. Selection should use calibration and validation. Leave the test recipe, route and settings unchanged until selection is fixed.

## Interventions and accounting

Stable and recovery measure the configured live model without wrapping its response. Stochastic repeats use the existing sampling controls. Hidden system instructions change the upstream request outside the detector's fingerprint. A controlled response transform substitutes specific malformed JSON, instruction, reasoning, semantic, refusal or style outputs after a genuine upstream call. The refusal intervention targets benign instruction probes whose normal validator expects an answer. Gradual and subtle recipes change intervention probability. A hidden substitution changes the exact model sent by the bridge after both models independently pass qualification. It requires an explicit eligible same-route substitute and an explicit substitution step in the local recipe. The default recipe omits this step when no such model is established.

The latency wrapper adds delay after actual inference. Provider inference latency is separately measured before that adjustment. Timeout, outage and 429 fault recipes inject observations locally without spending calls for affected probes. They do not measure the provider's natural failure rate. The explicit configuration intervention changes the client's fingerprint and should stop before inference. An internal SQL campaign record owns intervention truth. The detector consumes measurements and allowed configuration only. The dashboard exposes project-scoped aggregates, not record-by-record ground truth.

The JSON and JSONL exports include exact requested IDs, returned IDs and route when supplied, coverage of input and output usage, baseline sizes, stage timing, evidence and decision intervals. Internal request counts come from the ledger. Provider-reported costs remain unknown where the provider omits them. Runs stopped for quota stay in attempt history. Accuracy counts use completed monitoring windows and report inconclusive results. A healthy baseline is only a prerequisite. A single connection probe is never presented as accuracy evidence.

## Reproduction

```sh
python -m live_eval plan --profile fixed
python -m live_eval plan --profile sensitivity
python -m live_eval status
python -m live_eval catalog --provider Ollama
python -m live_eval verify --config config/live.local.json --provider Groq --model openai/gpt-oss-20b
python -m live_eval probe --config config/live.local.json --provider Groq --model openai/gpt-oss-20b
python -m live_eval run --config config/live.local.json --provider Ollama --model gemma3:1b --profile fixed --split calibration
uv run --with matplotlib python -m live_eval.plot .live-eval/results/ollama-gemma3_1b-fixed-calibration.json
```

Run after migrating the configured application database. For a timed schedule, supply --interval seconds and repeat the same command periodically. Resume respects the next scheduled timestamp and the existing ledger. Stop when the project cannot fit its complete reference budget. Do not increase provider limits without establishing real free coverage.
