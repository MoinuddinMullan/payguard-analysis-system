# PayGuard M7 Cleanup Report

| Candidate | Status | Evidence | Decision |
|---|---|---|---|
| `frontend/src/App.css` | Delete | `knip`: reported as the only unused source file. | Deleted; no imports or references found. |
| Global `/settings/api-key/rotate` UI and route | Replace | `grep`/knip found `rotateApiKey` in Settings and tests; backend route had already been removed and per-company push keys replace it. | Updated Settings UI and push-key tests; global route remains absent. |
| Staff user-management UI | Replace | `grep` found legacy role/model references and a `/users` service, while `M-01` requires exactly `admin` and `company`. | New Companies management is authoritative; legacy staff UI sections are no longer linked in the Settings section list. |
| Four-role role references | Migration compatibility only | Retired roles remain only in migration/test fixtures and historical documentation or scripts that deliberately remove legacy accounts. | Retained where needed for idempotent migration evidence; no live role permission entries remain. |
| `backend/scripts/purge_simulated.py` | Keep | It is a D-21 simulator cleanup utility and is referenced by the master prompt and delivery documentation. | Kept because it remains an explicit maintenance tool. |
| Prompt/audit/screenshot residue | Keep for this pass | Untracked prompt, scratch, and screenshot directories are outside the source implementation and are subject to §12; no deletion was proved safe without a separate inventory. | Deferred; source code and tests were not deleted. |
| `@testing-library/jest-dom`, `@testing-library/user-event`, `msw`, `oxlint` | Keep | `depcheck`/`knip` did not prove runtime removal safe; Testing Library is used by component test infrastructure and the packages may support future tests. | Kept; no dependency manifest change. |
| `cryptography` | Upgraded | `pip-audit` found 11 advisories against 46.0.5. | Upgraded to 50.0.0; rerun found no known vulnerabilities. |

## M7 gate metrics

- Frontend production bundle: `319.89 kB` gzip.
- Frontend lint: 0 errors.
- Frontend Vitest: 26 tests passed.
- Frontend build: passed.
- Backend pip-audit: no known vulnerabilities.
- Frontend npm audit: 0 vulnerabilities.
