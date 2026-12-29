# Assignment requirements mapping

| Requirement | Planned location | Status |
| --- | --- | --- |
| 10 scheduled customer visits for tomorrow | PostgreSQL seed/domain layer | Milestone 1 synthetic seed complete |
| 3 technicians and 4 waiting-list customers | PostgreSQL seed/domain layer | Milestone 1 synthetic seed complete |
| Calling agent states | `workflow/graph.py` calling node | Milestone 2 complete with text simulation |
| Bilingual detail agent and JSON extraction | `workflow/detail.py` Pydantic adapter | Milestone 2 deterministic adapter complete |
| Decision agent and human handoff | LangGraph decision/router nodes | Milestone 2 complete |
| RAG FAQ and price list | LangChain retriever | Milestone 3 complete with grounded evidence |
| LangSmith tracing | Environment/configured callbacks | Milestone 3 live traces verified |
| PostgreSQL and MongoDB | `infra/docker-compose.yml` | Milestone 1 healthy integration |
| Text-based calling simulation | Simulation API and scenario tests | Milestone 2 complete |
| React/TypeScript/Vite/Tailwind | `frontend/` | Milestone 4 dashboard complete |
| FastAPI/Pydantic | `backend/` | Foundation and scheduling API complete |
| Pytest/Ruff/Vitest | project configs/scripts | Milestone 1 checks complete |
| Operations dashboard | `frontend/src/main.tsx` | Milestone 4 complete; API-connected |

