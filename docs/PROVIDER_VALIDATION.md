# Provider compatibility

The mock integration suite exercises successful response parsing and usage accounting for all supported protocols. Paid integrations must be tested with a model ID and credentials authorized for actual inference. Successful mocks do not establish compatibility with a particular model, account or region.

| Adapter | Request controls sent by BehaviourLens | Capability and limits reference |
| --- | --- | --- |
| OpenAI | Chat Completions, max_tokens, temperature | [Chat Completions](https://developers.openai.com/api/reference/resources/chat) |
| Claude | Messages, max_tokens, temperature | [Messages](https://platform.claude.com/docs/en/api/messages) |
| Gemini | generateContent, maxOutputTokens, temperature | [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) |
| Groq | OpenAI-compatible Chat Completions, max_tokens, temperature | [Groq limits](https://console.groq.com/docs/rate-limits) |
| OpenRouter | OpenAI-compatible Chat Completions, max_tokens, temperature | [OpenRouter limits](https://openrouter.ai/docs/api/reference/limits) |
| Ollama | Chat, num_predict, temperature, stream disabled | [Ollama chat](https://docs.ollama.com/api/chat) |
| Compatible | OpenAI-compatible Chat Completions over approved HTTPS | Consult the endpoint operator |

Models can reject particular controls. Configure a model and endpoint whose published capabilities match these controls. The app uses provider-reported total tokens and a configurable upper USD per million tokens as an estimate. Account-specific limits, per-token prices, routing fees, and hidden usage require provider-side verification. Daily quotas reserve estimated spend before dispatch and conservatively retain reservations after ambiguous failures.

