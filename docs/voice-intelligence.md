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

Microphone permission is requested by the browser only after the operator presses Start microphone. Audio is sent only to the configured local API, is not written to disk, and is not retained by default. The local gateway now has RMS VAD, bounded binary buffers, sequence de-duplication, explicit interruption and cancellation events, and reconnect-safe sequence history. It does not claim uninterrupted full duplex.

FLEURS validation clips are cached outside Git under `data/voice_cache/` and are not customer data. The dataset is CC-BY-4.0 and its provenance, checksums and results are recorded by `scripts/benchmark_voice_fleurs.py` in [voice-benchmark-8b.json](evidence/voice-benchmark-8b.json). Exact model revisions and the measured default selection are in [voice-model-manifest.json](evidence/voice-model-manifest.json). FLEURS provides human-recorded English, Hindi and Telugu speech; it is general-domain read speech rather than appliance-service dialogue. Hinglish, noise, code-switching and appliance intent accuracy require a separately licensed/original corpus and are not inferred from FLEURS.

`VOICE_STT_MODE=local_whisper` enables actual local inference. The verified macOS TTS adapter uses the system `say` voices (English Aman, Hindi Lekha and Telugu Geeta) and returns ephemeral AIFF bytes from `/voice/tts/audio`; browser speech synthesis remains the fallback. No telephone integration or paid voice provider is used.

The 60-clip FLEURS results were: tiny WER 0.852 / CER 0.758 / 1,928 ms; base WER 0.806 / CER 0.711 / 3,563 ms; small WER 0.567 / CER 0.397 / 11,568 ms. Real-time factors were 0.098, 0.182 and 0.589 respectively. English was substantially better than Hindi/Telugu; Telugu remained weak for every model. `base` is the default latency/quality compromise, while `small` is an explicit quality mode. These are general read-speech results, not appliance intent accuracy.
