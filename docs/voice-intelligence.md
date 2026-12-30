# Milestone 8 — Real-time multilingual voice intelligence

The Voice Operations Studio adds browser microphone consent, recording indicators, language selection, transcript display, and browser speech-synthesis playback without contacting real customers or retaining raw audio by default.

## Adapters and operating modes

`VOICE_STT_MODE=local_whisper` enables the optional `faster-whisper` adapter. It loads the configured Whisper model on the server and returns the detected language, model name and measured latency. If the package or model weights are unavailable, the endpoint returns an explicit 503; it never relabels deterministic text as speech recognition.

The verified local environment installed `faster-whisper==1.2.1`, `ctranslate2==4.9.5`, `av==19.1.0` and `onnxruntime==1.32.0` from [requirements-voice.lock](../requirements-voice.lock). The adapter decodes audio into a 16 kHz mono array before inference to avoid a PyAV API mismatch in the upstream decoder.

The default `VOICE_STT_MODE=deterministic` accepts an explicit text fallback for repeatable tests. The response is labeled `deterministic_text_fallback` and includes a warning that no audio inference occurred. Text-to-speech uses a browser `speechSynthesis` contract; no server-side audio is generated or persisted in this milestone.

## Gemini Live investigation

The current official Live API documentation describes bidirectional audio sessions and bounded session/token limits, but the available model/tier differs by API surface. Google’s current Live examples state that Live Interactions require a paid-tier key, while the legacy `gemini-4-live` path is the free-tier-compatible exception. Because this project must remain zero-cost and the configured project’s Live quota was not independently confirmed, this milestone does not open a Gemini Live session or claim live-provider verification. The server WebSocket therefore remains a deterministic, authenticated workflow gateway until an authorized free-tier model and quota are explicitly confirmed.

## API

- `GET /api/v1/voice/capabilities` — reports configured mode, optional model availability, supported languages and limits.
- `POST /api/v1/voice/transcribe` — validates media type/size/duration and runs local Whisper or explicit fallback.
- `POST /api/v1/voice/tts` — returns the browser TTS adapter contract.
- `POST /api/v1/voice/turn` — routes a verified transcript through the existing LangGraph workflow.
- `WS /api/v1/voice/ws/{run_id}` — authenticated in enforced mode, bounded by `VOICE_SESSION_MAX_SECONDS`, supports text turns, cancellation and reconnect-safe state persistence. Binary audio is rejected unless a local streaming adapter is explicitly implemented.

Voice turns use the existing workflow state and scheduling services. A transcript cannot directly allocate or mutate a visit; the same explicit confirmation and conflict checks remain authoritative. WebSocket retries persist correlated workflow state rather than creating a new run.

## Privacy and limitations

Microphone permission is requested by the browser only after the operator presses Start microphone. Audio is sent only to the configured local API, is not written to disk, and is not retained by default. There is no telephone integration, paid voice provider, Gemini Live stream, or VAD model in this milestone. `scripts/evaluate_voice_local.py` records a genuine bounded model-execution smoke using synthetic silent WAV files in [voice-local-smoke.json](evidence/voice-local-smoke.json). It deliberately reports WER, CER and intent accuracy as null: no licensed/original speech corpus with reference transcripts was available, so silent audio cannot support an accuracy claim.
