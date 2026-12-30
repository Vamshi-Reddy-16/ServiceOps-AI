# Changelog

## Unreleased — Milestone 14

- Remediated container base-image vulnerabilities using pinned Alpine images
  and package upgrades.
- Added a production runtime dependency lock excluding test and lint tools.
- Pinned Node and Nginx build/runtime digests.
- Preserved exact pre-remediation and final Trivy reports.
- Hardened the Redis worker loop against idle socket timeouts.

The project remains a local, synthetic-data demonstration. No cloud or
production deployment is claimed.
