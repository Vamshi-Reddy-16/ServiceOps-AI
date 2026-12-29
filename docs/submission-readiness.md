# Milestone 5 submission readiness

## Reproducible verification

Run the local infrastructure and application:

```bash
docker compose -f infra/docker-compose.yml up -d
conda run -n serviceops-ai alembic upgrade head
PYTHONPATH=backend conda run -n serviceops-ai uvicorn serviceops_api.main:app --host 127.0.0.1 --port 8000
cd frontend && npm run dev -- --host 127.0.0.1
```

Run the complete checks:

```bash
conda run -n serviceops-ai pytest -q
ruff check backend
ruff format --check backend
cd frontend
npm run lint
npm run test -- --run
npm run build
npx playwright test --config=playwright.config.mjs
```

## Evidence observed

- PostgreSQL and MongoDB Compose containers were healthy.
- `/api/v1/readiness` returned `ready=true`, `postgres=true`, and `mongodb=true`.
- The Asia/Kolkata tomorrow dashboard showed 10 visits, 3 technicians, 10 active allocations and 4 waiting-list entries.
- The Chromium desktop test loaded real API data, started a conversation, submitted IVR key `1`, verified required detail clarification, and ran the full-day simulation.
- The Chromium mobile test loaded the responsive schedule, visit table, simulator, waiting list, decisions and escalation panels.
- Backend regression: 20 passed.
- Frontend unit tests: 3 passed in 2 files.
- TypeScript, Ruff, formatting and Vite production build passed.
- Training dataset validation: exactly 10 JSONL examples passed Pydantic validation.
- Existing integration coverage validates all eight assignment scenarios, transactional conflict protection, cancellation, rescheduling, waiting-list promotion, human escalation and Mongo persistence.

## Screenshots

- [Desktop dashboard](evidence/dashboard-desktop.png)
- [Desktop conversation state](evidence/dashboard-conversation.png)
- [Mobile dashboard](evidence/dashboard-mobile.png)

The screenshots contain synthetic fixture names and operational records only. They are genuine Chromium captures of the running local application, not mockups.

## Assignment verdict

The required assignment scope is implemented and locally verified through Milestone 5. Gemini and LangSmith evidence is documented in [live-verification.md](live-verification.md). Remaining limitations are intentionally scoped: no authentication layer, no live telephone integration, and no production deployment. No API keys or local `.env` files are tracked.
