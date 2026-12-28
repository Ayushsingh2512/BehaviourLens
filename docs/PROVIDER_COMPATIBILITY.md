# Provider compatibility and account qualification

A catalog lookup identifies a model that an endpoint advertises. The campaign separately requires exact route, output limit and temperature controls, account eligibility, and provider-enforced protection against exceeding a free allowance. Local request limits are conservative application caps. They do not replace provider limits.

| Provider | Environment | Exact candidates | Dispatch gate |
| --- | --- | --- | --- |
| Gemini | GEMINI_API_KEY | gemini-3.1-flash-lite | Authenticated catalog must list generateContent. Verify the project cannot incur charges and the model and controls are available on its plan. |
| Groq | GROQ_API_KEY | openai/gpt-oss-20b, openai/gpt-oss-120b, llama-3.1-8b-instant | Verify the model's free-plan row, account limit and accepted controls. Catalog membership alone does not verify the free tier. |
| OpenRouter | OPENROUTER_API_KEY | google/gemma-4-26b-a4b-it:free, liquid/lfm-3-1.7b:free | Require the exact free variant, a pinned zero-price provider with both controls, and no fallback. The no-purchase cap is at most 20 RPM and 50 RPD. |
| Cerebras | CEREBRAS_API_KEY | gpt-oss-120b candidate | Verify Shared Inference trial eligibility, a positive nonbillable balance, and no automatic paid fallback. Trial balance is operator evidence and never inferred from a key. |
| Cloudflare | CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID | @cf/meta/llama-3.1-8b-instruct-fp8-fast candidate | Require an authenticated text-generation listing, current eligibility under the Workers Free plan, and an account that cannot bill after the allowance. Cloudflare accounts in paid mode are outside this harness. |
| Ollama | OLLAMA_BASE_URL | gemma3:1b, gemma3:4b, qwen3:1.7b | A loopback server must list an installed local model with a digest and nonzero size. No pulling, cloud models or remote hosts are authorized by the harness. |

The Cloudflare FP8 candidate replaces the older non-FP8 fast identifier as a qualification candidate. The old identifier appears in the provider's planned deprecation notice. A candidate is not counted as available or tested until the local account check succeeds. No automated fallback selects another model. Record explicit free substitutes in the local matrix with a separate qualification.

References for verifying current terms and controls.

- [Gemini model catalog](https://ai.google.dev/gemini-api/docs/models) and [billing terms](https://ai.google.dev/gemini-api/docs/billing)
- [Groq supported models](https://console.groq.com/docs/models) and [rate limits](https://console.groq.com/docs/rate-limits)
- [OpenRouter free models](https://openrouter.ai/collections/free-models) and [provider routing](https://openrouter.ai/docs/guides/routing/provider-selection)
- [Cerebras model catalog](https://inference-docs.cerebras.ai/models/overview) and [trial and quota rules](https://inference-docs.cerebras.ai/support/rate-limits)
- [Cloudflare model](https://developers.cloudflare.com/workers-ai/models/llama-3.1-8b-instruct-fp8-fast/), [pricing and Free plan](https://developers.cloudflare.com/workers-ai/platform/pricing/), and [deprecation notice](https://developers.cloudflare.com/changelog/post/2026-05-08-planned-model-deprecations/)
- [Ollama list models](https://docs.ollama.com/api/tags) and [chat controls](https://docs.ollama.com/api/chat)
