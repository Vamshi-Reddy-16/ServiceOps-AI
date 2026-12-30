# Milestone tracking

## Milestone 0 — foundation

- [x] Inspect repository and installed tools.
- [x] Create clean monorepo structure.
- [x] Configure backend and frontend foundations.
- [x] Add environment configuration and `.env.example`.
- [x] Configure PostgreSQL and MongoDB through Docker Compose.
- [x] Implement basic backend health endpoint.
- [x] Create initial frontend application shell.
- [x] Write architecture and requirements documents.
- [x] Establish formatting, linting and testing commands.
- [x] Run available verification checks.
- [x] Commit the verified implementation locally.

## Milestone 1 — database foundations and GitHub integration

- [x] Verify Python 3.12, Docker Engine and Docker Compose.
- [x] Create and push private GitHub repository.
- [x] Start healthy PostgreSQL and MongoDB Compose services.
- [x] Add SQLAlchemy models and Alembic migration.
- [x] Add MongoDB repositories with schema-versioned documents.
- [x] Add deterministic, idempotent synthetic seed command.
- [x] Add transactional scheduling, cancellation and allocation conflict foundations.
- [x] Add REST endpoints and readiness checks.
- [x] Add real PostgreSQL/MongoDB integration tests and evidence queries.
- [x] Update documentation and verification commands.

## Milestone 2 — LangGraph workflow and scheduling intelligence

- [x] Correct date-scoped simulation IDs, non-dialable fixtures and seed replay behaviour.
- [x] Freeze the initial Alembic migration and verify fresh/existing database upgrades.
- [x] Add typed LangGraph state and compiled conditional agent graph.
- [x] Add deterministic bilingual detail extraction adapter.
- [x] Add calling, decision, human handoff and durable do-not-call handling.
- [x] Add transactional rescheduling and explicit waiting-list promotion.
- [x] Add persistent simulation API and correlated workflow state/history.
- [x] Add all eight assignment scenario fixtures and live integration tests.
- [x] Gemini model calls, production RAG and LangSmith tracing were delivered in Milestone 3.

## Milestone 3 — Gemini, multilingual intelligence, RAG and LangSmith

- [x] Correct multi-turn intent preservation, detail merging and transcript persistence.
- [x] Add optional, explicitly configured LangChain Google GenAI structured extraction adapter.
- [x] Add multilingual deterministic fixtures and exactly ten schema-validated JSONL examples.
- [x] Add synthetic FAQ/price-list documents and local grounded retrieval with stable evidence IDs.
- [x] Route supported questions through the compiled graph and escalate unsupported questions.
- [x] Add prompt-injection regression coverage and provider-failure-safe fallback metadata.
- [x] Live Gemini smoke evaluation with bounded synthetic English/Hindi/Hinglish cases.
- [x] Genuine LangSmith success/failure traces and shareable URLs.

## Milestone 4 — operations dashboard

- [x] Build responsive React/TypeScript/Tailwind operations dashboard.
- [x] Connect schedule, visits, technicians, slots, waiting list and readiness data to FastAPI.
- [x] Display decisions, transcripts, extracted JSON, RAG evidence and human escalations.
- [x] Add interactive text conversation simulation with deterministic/Gemini mode labeling.
- [x] Add full-day simulation controls and result reconciliation view.
- [x] Add loading, empty, error and responsive states.
- [x] Extend workflow API response schema without changing persistence or scheduling constraints.
- [x] Verify backend regression, frontend tests, TypeScript and production build.
- [x] Verify desktop and mobile dashboards with local Playwright Chromium.
- [x] Capture genuine desktop, conversation and mobile dashboard screenshots.

## Milestone 5 — final verification and submission readiness

- [x] Recheck original assignment requirements and update the compliance mapping.
- [x] Run PostgreSQL, MongoDB, FastAPI and React together.
- [x] Verify desktop/mobile UI and interactive conversation/full-day simulation with local Chromium.
- [x] Validate all eight assignment scenarios and exactly ten JSONL training examples.
- [x] Verify database readiness, allocation conflict protection, cancellation, rescheduling and escalation persistence.
- [x] Confirm live Gemini and LangSmith evidence remains documented.
- [x] Verify credentials are ignored, dependency installation is clean and the repository is synchronized.
- [x] Run the complete regression, lint, formatting, frontend and production-build gates.

## Milestone 6 — production security and identity extension

- [x] Argon2id users, secure sessions, revocation and CSRF protection implemented.
- [x] Administrator, operations manager, technician, escalation agent and read-only analyst roles defined.
- [x] Authentication and administrative audit endpoints added with backend-enforced protected resources.
- [x] Rate limiting, trusted hosts, request-size limits, security headers, correlation IDs and sanitized errors added.
- [x] Frontend authentication gate supports responsive sign-in and registration when `VITE_SECURITY_ENFORCED=true`.
- [x] Existing synthetic operations dashboard remains available in local demo mode and preserves M5 scenarios.
- [ ] Production deployment, external identity provider integration and full browser role matrix remain portfolio extensions outside the internship assignment.

## Milestone 6B — security remediation and dependency modernization

- [x] Upgraded LangChain/LangGraph/LangSmith/Google GenAI and pytest to patched compatible releases.
- [x] Added reproducible `requirements.lock` and fresh Python 3.12 installation verification.
- [x] Added fail-closed production configuration and optional Redis-backed rate limiting.
- [x] Added five-role protected-endpoint, mutation, role-manipulation and session-ownership tests.
- [x] Added GitHub Actions gates for pip-audit, Bandit, npm audit, Ruff, tests, builds, gitleaks and SBOM generation.
- [x] Added Dependabot configuration and security threat-model documentation.
- [x] Re-ran bounded live Gemini English/Hindi/Hinglish extraction, grounded RAG and controlled provider failure after upgrades.

## Milestone 7 — advanced multilingual RAG and retrieval evaluation

- [x] Added authorized PDF/TXT/Markdown/CSV/JSON ingestion with SHA-256 deduplication, document versions, stable chunks and indexing status.
- [x] Added PostgreSQL-persisted deterministic embeddings, BM25, semantic scoring, reciprocal-rank fusion and optional CrossEncoder reranking.
- [x] Integrated hybrid evidence into the LangGraph RAG node with configured-threshold abstention and human escalation.
- [x] Added role-enforced knowledge APIs and dashboard upload, search, source-score and benchmark views.
- [x] Generated and validated exactly 200 versioned synthetic multilingual evaluation records with dev/held-out test splits.
- [x] Measured BM25, dense hashed offline proxy and hybrid RRF metrics in `docs/evidence/retrieval-benchmark.json`.
- [ ] A manually reviewed, real-world multilingual relevance set and downloaded sentence-transformer benchmark remain follow-up work; the checked-in benchmark explicitly uses synthetic fixtures and an offline deterministic proxy.

## Milestone 7B — real semantic retrieval verification

- [x] Downloaded and executed `intfloat/multilingual-e5-small` weights locally on Apple Silicon; recorded 384-dimensional embeddings and runtime metadata.
- [x] Downloaded and executed the Apache-2.0 multilingual mMARCO MiniLM CrossEncoder; recorded real reranker inference latency.
- [x] Added a separate real-weight evaluator for BM25, hash proxy, transformer dense, hybrid RRF and hybrid reranking.
- [x] Added development-only threshold calibration, held-out abstention metrics and query-level failure analysis.
- [x] Added an explicit relevance-data audit documenting duplicate templates, cross-language leakage and synthetic label status.
- [x] Updated the dashboard benchmark view to label real model-weight results separately from the hash baseline.
- [ ] Replacing the synthetic fixture with an independently verified, manually reviewed relevance set remains required before claiming production-quality evaluation.

## Milestone 7C — final retrieval research milestone

- [x] Replaced the duplicate-heavy fixture with 304 distinct synthetic multilingual queries and a 24-document appliance-service/distractor corpus.
- [x] Enforced family-disjoint development/test splits with automated exact-duplicate, near-duplicate, label and split-integrity checks.
- [x] Reran BM25, hash proxy, E5 dense, hybrid RRF, full cross-encoder and candidate-pruned cross-encoder comparisons using downloaded weights.
- [x] Added per-language metrics, approximate 95% confidence intervals, held-out failure analysis and development-only abstention calibration.
- [x] Reduced cross-encoder latency from approximately 10.2 seconds to 2.6 seconds through candidate pruning and batching.
- [x] Updated dashboard and evidence artifacts with the real 7C report and explicit synthetic-label limitations.
- [ ] Held-out false acceptance remains non-zero for some methods because unsupported semantic families are deliberately unseen during calibration; an independently reviewed dataset is still required for stronger rejection claims.

## Milestone 8 — real-time multilingual voice intelligence

- [x] Added microphone consent, recording indicators, language selection, bounded audio validation and responsive Voice Operations Studio UI.
- [x] Added explicit local Whisper adapter with model/latency metadata and deterministic text fallback that is never presented as speech inference.
- [x] Added local macOS TTS generation with browser fallback, authenticated bounded WebSocket text gateway, cancellation handling and correlated workflow persistence.
- [x] Routed voice transcripts through the existing LangGraph interaction path without bypassing scheduling confirmation or database constraints.
- [x] Added voice API validation tests and documentation for privacy, supported languages and operating modes.
- [x] Milestone 8B added licensed FLEURS provenance, real tiny/base/small benchmark tooling, local RMS VAD, binary chunk sequencing/backpressure and audio-fixture verification.
- [ ] FLEURS is not appliance-domain or Hinglish speech; human-vs-synthesized appliance utterance accuracy, code-switching/noise evaluation and Gemini Live remain intentionally unverified.

## Milestone 9 — intelligent technician scheduling and predictive ML

- [x] Added forward PostgreSQL migration for technician skills, visit duration/priority/location metadata and approval-backed optimization runs.
- [x] Added OR-Tools CP-SAT scheduling with hard slot/visit constraints, configurable objective weights and deterministic greedy fallback.
- [x] Added proposal-only optimization API and authorized transactional approval using the existing allocation service.
- [x] Added temporal synthetic cancellation/no-show and service-duration baseline experiments with Logistic Regression, Random Forest, Gradient Boosting and Ridge models.
- [x] Added local MLflow tracking, dataset fingerprints and a reproducible 1,000-scenario benchmark artifact.
- [x] Added Scheduling Intelligence dashboard controls for objective weights, proposals, approval state, constraint violations and solve time.
- [ ] Real operational travel data, technician skill certification data and real-world cancellation labels remain outside the assignment scope and are not claimed.

## Milestone 10 — distributed agent execution and durable workflows

- [x] Added PostgreSQL-backed background job ledger with Redis priority wake-up queues, leases, progress, deadlines, cancellation, retry and idempotency keys.
- [x] Added worker entry point and Compose worker profile for optimization, indexing, transcription, evaluation and full-day simulation jobs.
- [x] Added durable LangGraph workflow checkpoints and retryable PostgreSQL-to-MongoDB outbox events.
- [x] Added bounded Gemini retries, exponential backoff, execution budget configuration and circuit-breaker failure state.
- [x] Added Prometheus-compatible redacted counters, correlation IDs and an Agent Operations Center with SSE job progress.
- [x] Verified real local Redis enqueue/worker execution, duplicate suppression, PostgreSQL checkpoints and MongoDB outbox synchronization.
- [x] Milestone 10 local Redis enqueue, checkpoint and outbox evidence was verified; controlled fault experiments are recorded in the Milestone 12 evidence artifact.

## Milestone 11 — empirical evaluation and reliability

- [x] Deterministic versioned evaluation suites for extraction, intent, grounding and escalation.
- [x] JSON and CSV evidence artifacts with dataset fingerprint and explicit thresholds.
- [x] CI deterministic regression gate.
- [x] Evaluation Studio API and dashboard with unavailable-state handling and downloads.
- [x] Safe local reliability script measuring real PostgreSQL enqueue latency.
- [x] Controlled worker termination/lease expiry, Redis outage, MongoDB outage/outbox recovery and dead-letter processing executed against local Compose services.
- [ ] Bounded live Gemini comparisons and fresh LangSmith trace references remain blocked when credentials/quota are not present in the execution environment.
- [x] Hosted CI for Milestone 11 succeeded: run 52736989878.

## Milestone 12 — premium Operations Studio and closure evidence

- [x] Added redacted operational report API with reproducible JSON, CSV and PDF exports.
- [x] Added responsive sidebar navigation, command palette, theme toggle and module anchors.
- [x] Expanded deterministic synthetic evaluation to exactly 100 labeled scenarios.
- [x] Executed controlled local worker recovery, Redis/Mongo outage, outbox recovery and dead-letter tests.
- [ ] Live Gemini model comparison and fresh LangSmith traces require configured credentials and confirmed quota; no live call is claimed when unavailable.

## Milestone 13 — containerized infrastructure and observability

- [x] Added non-root multi-stage backend and frontend images.
- [x] Added full Compose stack with migration ordering, health checks, persistent volumes, worker, Nginx, Prometheus and Grafana.
- [x] Added real Prometheus scrape configuration and provisioned Grafana dashboards.
- [x] Added PostgreSQL/MongoDB backup and restore scripts and executed a local round-trip.
- [x] Verified the containerized dashboard through Playwright: 5 default-mode tests passed; the opt-in secure-mode test also passed separately with enforced security.
- [x] Verified local ARM64 image builds, API readiness, report export and resource snapshot.
- [ ] No cloud/production deployment is claimed; live Gemini/LangSmith remain credential-dependent.

## Milestone 14 — final security remediation and release preparation

- [x] Evaluated maintained Python, Node and Nginx Alpine images and pinned verified digests.
- [x] Added package upgrades in both runtime images and removed test/lint packages from the backend runtime lock.
- [x] Rebuilt and locally scanned backend and frontend runtime images: 0 HIGH and 0 CRITICAL findings each.
- [x] Preserved exact pre-remediation and final Trivy JSON evidence with advisory IDs, packages and fixed versions.
- [x] Hardened Redis worker idle-timeout recovery and verified the worker remains running.
- [x] Hosted CI passed on the release commit and `v1.0.0-rc.1` was preserved as the stable fallback.
- [ ] No production deployment or paid external service is claimed.

## Milestone 15 — premium Operations Studio and optional Twilio adapter

- [x] Applied the InsureTwin Sprint visual principles to the existing dashboard while preserving all ServiceOps modules and the light/dark toggle.
- [x] Added consent-gated, server-side Twilio configuration, IVR 1/2/3 routing, signature validation, status and Mongo-backed call history.
- [x] Deterministic mode is explicit and safe when Twilio is not configured; local verification placed no telephone call.
- [x] Added an explicit Nginx WebSocket upgrade location and optional Twilio environment variables to Compose and `.env.example`.
- [x] Rebuilt the container stack and verified PostgreSQL/MongoDB readiness through FastAPI and Nginx.
- [x] Backend regression 43 passed; frontend lint/build passed; Vitest 3 passed; container Playwright desktop/mobile/voice smoke 3 passed with one secure-mode test skipped because the stack was intentionally deterministic.
- [x] Captured refreshed dashboard screenshots under `docs/evidence/`.
