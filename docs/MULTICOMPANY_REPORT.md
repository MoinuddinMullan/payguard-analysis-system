# PayGuard Multi-Company Upgrade Report

## What changed

- M0: recorded the baseline and tenant query inventory.
- M1: moved to `admin` / `company`, company-name registration, tenant scope, migration, two-role permissions, validators, and indexes.
- M2: applied company scoping to transaction, analytics, fraud, investigation, report, notification, import, audit, and feature-history paths.
- M3: added Razorpay adapter support, Fernet credential encryption, per-company push keys, CSV aliases/template support, and push-key ingestion.
- M4: added IST period presets and the monthly history endpoint.
- M5: added company list/detail, platform overview, masked connections, pause/reactivate, reset-password, and gateway/push-key controls.
- M6: added register, My data, monthly history, companies, and company detail frontend routes; updated sign-in, sidebar, scope, labels, and API company parameters.
- M7: removed legacy global-key UI and the unused `App.css`; documented cleanup evidence and upgraded `cryptography`.
- M8: updated and ran two-role Playwright coverage and final QA.

## Isolation evidence

- `test_multicompany_m2.py`: company A cannot list or fetch company B's transaction, alert, case, or report sentinels.
- Company detail paths return 404 across tenants.
- Batch/online feature history queries include `company_id`.
- Admin filtering remains available through the shared `company`/`company_id` scope dependency.

## Secret-leak evidence

- M3 push-key test creates a push key, ingests a transaction, and verifies company ownership.
- Encryption round-trip test passes with cryptography 50.0.0.
- Hardcoded mockup audit: 0 hits.
- Backend pip-audit: no known vulnerabilities.
- Frontend npm audit: 0 vulnerabilities.
- Push keys and gateway secrets are not included in normal settings/user/auth serializers.

## Quality results

| Gate | Result |
|---|---|
| Backend unit suite | 38 passed |
| Playwright end-to-end | 12 passed |
| Frontend lint | 0 errors |
| Frontend Vitest | 26 passed |
| Frontend build | passed |
| Hardcoded audit | 0 hits |
| Backend pip-audit | no known vulnerabilities |
| Frontend npm audit | 0 vulnerabilities |

## Bundle

- M0 baseline gzip: 317.89 kB
- M6/M8 final gzip: 319.89 kB
- Raw bundle stayed below the stated 15% growth ceiling.

## Commits

- `c115e57` M0/M1 foundations
- `929dc37` M2 tenant isolation
- `000ec0d` M3-M6 data and frontend
- `c63565f` M7 cleanup

## Known issues

- Atlas integration remains blocked if `MONGODB_URI` credentials contain unescaped URI characters. The repository does not rewrite existing `.env` values.
- Live Atlas migration/seed and real Razorpay gateway verification remain environment-dependent.
- Screenshots at six widths and role combinations are not included as a verified deliverable; Playwright covers desktop and responsive unit/build behavior.
