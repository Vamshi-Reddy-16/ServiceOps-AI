# Milestone 15 — Premium Operations Studio and optional Twilio adapter

This milestone refreshes the existing dashboard using the local InsureTwin AI Gemini Sprint reference principles: an editorial serif heading hierarchy, restrained forest-green accent system, refined cards, consistent spacing, responsive navigation, and a light theme with a retained dark-theme toggle. Existing ServiceOps modules and deterministic workflow controls remain in place.

## Optional telephony

The backend exposes `GET /api/v1/twilio/status`, `POST /api/v1/twilio/calls`, `GET /api/v1/twilio/calls`, and `POST /api/v1/twilio/webhook/voice`. Twilio is enabled only when `TWILIO_ENABLED=true`, account credentials, a verified `TWILIO_FROM_NUMBER`, and a public `TWILIO_WEBHOOK_BASE_URL` are configured. Outbound requests additionally require an E.164 test number and an explicit consent flag. Webhooks validate `X-Twilio-Signature` when verification is enabled. IVR digits 1/2/3 are forwarded to the existing workflow response path; scheduling rules are not bypassed.

When these settings are absent, the API returns `mode=deterministic`, persists a call-history record stating that no telephone call was placed, and does not contact Twilio. No Twilio account, number, paid API or real customer call was used in local verification.

## Verification evidence

- Rebuilt backend and frontend images and started the Compose stack with PostgreSQL, MongoDB, Redis, FastAPI, worker, Nginx and frontend.
- Readiness: PostgreSQL and MongoDB both reported `true`.
- Twilio status through Nginx: deterministic mode, disabled, no call placed.
- Consent-gated test request: `status=simulated`, `provider=deterministic`, `placed=false`.
- Backend regression: 43 passed.
- Frontend lint/build: passed; Vitest: 3 passed.
- Container Playwright smoke against `http://127.0.0.1:8080`: 3 passed, 1 expected secure-mode test skipped because the local stack was deterministic (`SECURITY_ENFORCED=false`). Desktop, mobile and voice checks passed.
- Genuine refreshed screenshots: `docs/evidence/dashboard-desktop.png`, `dashboard-mobile.png`, `dashboard-conversation.png`, and `dashboard-voice.png`.

The default Playwright URL can be occupied by an unrelated local development process. Release verification uses `PLAYWRIGHT_BASE_URL=http://127.0.0.1:8080` explicitly.
