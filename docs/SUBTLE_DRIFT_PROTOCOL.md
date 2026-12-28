# Qwen3 subtle drift protocol

The fixed-profile experiment uses `qwen3:1.7b` through the Ollama adapter with thinking disabled and a 1,024-token context. The suite contains one exact instruction probe. Start with two independent 20-call reference panels and a 20-call unchanged control. Then collect a 20-call intervention panel. The graph can collect an independent confirmation panel if the unchanged detector selects it.

The wrapper appends a trailing period to approximately 20% of actual instruction responses, sampled independently per planned observation by the seeded wrapper. The expected effect at 100% baseline adherence is a 20-percentage-point drop. The exact realized fraction can vary. The wrapper preserves the text otherwise. The detector receives its usual measured features and does not receive intervention labels. Model, suite, settings, thresholds and sample plan stay fixed across the experiment. Keep the result even if no candidate is detected.

The execution window is approximately 10 minutes. Twenty calls form 10 block observations per panel. One episode at this size is exploratory, regardless of classification. Use [the recorded recipe](../config/qwen3-subtle-drift.json).

The initial attempt timed out before catalog verification. The retry used the same prespecified recipe and the existing 12-second per-request timeout.
