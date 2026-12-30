# Milestone 14 security remediation

This audit was executed locally on Apple Silicon on 2026-12-30 with Trivy
0.70.0 and its downloaded vulnerability database. The reports in
`docs/evidence/` are machine-generated scan evidence; they are not claims of
production deployment or exploitability testing.

## Container remediation

The pre-remediation Alpine backend candidate reported 31 HIGH findings and no
CRITICAL findings. The exact records are preserved in
`docs/evidence/trivy-backend-pre-remediation.json`. The previous Nginx digest
reported 80 HIGH/CRITICAL findings, including CRITICAL `CVE-2026-111497` in
`brotli-libs` and CRITICAL `CVE-2026-31789` in `libcrypto3`/`libssl3`. Complete
package, severity, status and fixed-version records are preserved in
`docs/evidence/trivy-frontend-pre-remediation.json`.

Final images use pinned Alpine digests and upgrade the package set inside the
image:

| Image | Base | Final scan |
|---|---|---:|
| Backend | `python:3.12-alpine3.22@sha256:a190708a2dec1bd18b1decb539f8e8f5407abaa9bf39cacda583f7f8c11db322` | 0 HIGH, 0 CRITICAL |
| Frontend runtime | `nginx:1.29-alpine@sha256:5616878291a2eed594aee8db4dade5878cf7edcb475e59193904b198d9b830de` | 0 HIGH, 0 CRITICAL |

The Node build stage is pinned to
`node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f`.
The backend uses `requirements.runtime.lock`, excluding test and lint tools.
Both runtime images run as non-root users. No advisories were suppressed.

Final reports are `trivy-backend-final.json` and `trivy-frontend-final.json`.

## Release gates

- The release tag must remain absent until the final hosted workflow passes.
- Trivy failures are release blockers; `ignore-unfixed` and reduced severity
  lists must not be used to obtain a green check.
- No cloud or production deployment is claimed.

## Reproduction

```bash
export PATH="$HOME/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker build --file infra/backend.Dockerfile --tag serviceops-ai-backend:scan .
docker build --file infra/frontend.Dockerfile --tag serviceops-ai-frontend:scan .
docker save serviceops-ai-backend:scan -o /tmp/serviceops-backend.tar
docker save serviceops-ai-frontend:scan -o /tmp/serviceops-frontend.tar
docker run --rm -v /tmp:/work aquasec/trivy:0.70.0 image --input /work/serviceops-backend.tar --scanners vuln --severity HIGH,CRITICAL
docker run --rm -v /tmp:/work aquasec/trivy:0.70.0 image --input /work/serviceops-frontend.tar --scanners vuln --severity HIGH,CRITICAL
```
