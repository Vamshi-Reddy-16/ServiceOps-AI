# Assignment requirements mapping

| Requirement | Planned location | Status |
| --- | --- | --- |
| 10 scheduled customer visits for tomorrow | PostgreSQL seed/domain layer and dashboard | Verified for 31 Dec 2026 synthetic fixture |
| 3 technicians and 4 waiting-list customers | PostgreSQL seed/domain layer and dashboard | Verified in API and Chromium screenshots |
| Safe technician scheduling | Transactional allocation service, CP-SAT proposal engine and human approval route | Milestone 9 extension; synthetic fixture evidence only |
| Calling agent states | `workflow/graph.py` calling node | Milestone 2 complete with text simulation |
| Bilingual detail agent and JSON extraction | `workflow/detail.py` Pydantic adapter | Milestone 2 deterministic adapter complete |
| Decision agent and human handoff | LangGraph decision/router nodes | Milestone 2 complete |
| RAG FAQ and price list | LangChain retriever | Milestone 3 complete with grounded evidence |
| LangSmith tracing | Environment/configured callbacks | Milestone 3 live traces verified |
| PostgreSQL and MongoDB | `infra/docker-compose.yml` | Milestone 1 healthy integration |
| Text-based calling simulation | Simulation API, dashboard and scenario tests | Milestone 5 verified |
| React/TypeScript/Vite/Tailwind | `frontend/` | Milestone 4 dashboard complete |
| FastAPI/Pydantic | `backend/` | Foundation and scheduling API complete |
| Pytest/Ruff/Vitest | project configs/scripts | Milestone 5 regression checks passed |
| Operations dashboard | `frontend/src/main.tsx` | Milestone 5 desktop/mobile verification passed |
| Identity and security extension | `backend/serviceops_api/auth_api.py`, `security.py` | Milestone 6 implemented with configurable secure mode |

