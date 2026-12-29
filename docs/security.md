# Security architecture and threat model

## Controls

- Argon2id password hashes; raw passwords and API keys are never persisted.
- HttpOnly session cookies, separate CSRF tokens, expiry and explicit revocation.
- Backend RBAC for administrator, operations manager, technician, escalation
  agent and read-only analyst. Schedule mutations are restricted to
  administrator/operations manager; call-response writes also allow escalation
  agents.
- Trusted hosts, configurable CORS, request-size limits, login rate limiting,
  security headers, correlation IDs and sanitized internal errors.
- Rate limiting is process-local by default and can use Redis with `REDIS_URL`.
  Production fails closed if a configured Redis service is unavailable.
- Audit records contain identifiers and action metadata, not passwords, tokens,
  transcript bodies or API keys. LangSmith metadata is configured without
  credentials or customer PII.

## Threat model

| Threat | Mitigation | Verification |
| --- | --- | --- |
| Credential theft | Argon2id, HttpOnly cookies, CSRF and revocation | Auth/CSRF tests |
| Brute-force login | Per-IP/path limits; Redis-backed option | Middleware and CI tests |
| Privilege escalation | Dependency-level role checks on reads, admin APIs and mutations | Five-role matrix |
| Cross-user session revocation | Session owner predicate | Ownership test |
| Host/header abuse | TrustedHost and security headers | Header/host test |
| Prompt injection or unsafe model output | Untrusted-content prompts, Pydantic validation, deterministic scheduling boundary | Existing scenario/RAG tests |
| Secret leakage | `.gitignore`, secret scan, redacted audit metadata and CI gitleaks | CI workflow and repository scan |

Local demo mode is deliberately isolated: `SECURITY_ENFORCED=false` is for the
synthetic dashboard only. `APP_ENV=production` now raises configuration error
unless `SECURITY_ENFORCED=true`.

## Known limits

This remains an internship-scale modular monolith. Redis is optional rather than
a required production cluster, there is no external identity provider or MFA,
and deployment TLS/secret management remains platform responsibility. The
authorization model is role/resource based; technician-to-customer tenancy is
not represented because the assignment has no real technician identity data.
