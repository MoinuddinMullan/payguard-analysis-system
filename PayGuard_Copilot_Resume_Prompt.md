# PayGuard — Resume and Finish (GitHub Copilot Agent)

## 0. Your situation
You are taking over PayGuard, a half-built project. A previous agent (Google Antigravity) built part of it and stopped when its usage limit ran out. It may have stopped in the middle of a file, a database seed, or a training run.

Your job: find out what is really done, keep the good work, fix what is broken, and finish the whole project. Do not start again from zero.

## 1. Files to read first
Read these completely, in chunks if a file is long. Never act on a partial or truncated read.

1. This file.
2. `PayGuard_Antigravity_Master_Prompt.md`: the build specification (called "the Master Prompt" below).
3. `PayGuard_Project_Requirements.md`: the functional requirements.
4. `AGENTS.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, if they exist.
5. The Stitch HTML file of a page, each time you work on that page.

Find files by search if the paths differ. If the Master Prompt or the requirements file is missing, stop and ask me.

The Master Prompt still applies in full: its decisions (D-01 to D-32), rules, database design, API, ML method, UI, gates and Definition of Done. Where it says Antigravity, it now means you. This file changes only how you start and how you work. Use your own tools (workspace search, file editing, terminal); skip any Antigravity-only feature.

## 2. Audit before you change any code
1. Run `git status` and `git log --oneline -30`. If there is no repository, run `git init`.
2. Protect the current work. First confirm `.env` files, `.venv`, `node_modules`, model files and uploads are ignored. Then commit everything else as `chore: checkpoint before Copilot takeover`.
3. List the project tree (skip `node_modules` and `.venv`).
4. Treat `PROGRESS.md` as a claim, not proof. Verify each claim by running it.
5. Check for half-written work: `python -m compileall -q app scripts tests` inside `backend/`, `pytest -q`, `npm run build` and `npm run check` inside `frontend/`.
6. Search for unfinished work: `PagePlaceholder`, `TODO`, `FIXME`, `NotImplementedError`, empty function bodies, and hard-coded display data in `frontend/src/pages`.
7. Compare the code with the phase table below and with each gate in Master Prompt §9.

Mark each phase DONE (gate passes now), PARTIAL, BROKEN or MISSING. A file that exists does not make a phase done.

| Phase | Evidence to look for |
|---|---|
| P0 Setup | `.gitignore`, both `.env.example` files, `check_db` prints OK, 13 HTML files in `design-reference/stitch/` |
| P1 Backend core | Auth, role checks, audit and settings tests pass; `/api/health` is ok |
| P2 Data | Generator repeatable and self-checks pass; CSV import and transaction APIs tested |
| P3 Frontend base | `npm run check` green; sign-in works; all 13 routes exist |
| P4 Analytics pages | Explorer, Overview, Failures, Merchants, Customers use real APIs |
| P5 ML | Parity test passes; measured `model_metrics`; model files load; ML Lab works; notebooks run |
| P6 Fraud workflow | Scoring, alerts, cases, state machine; Fraud and Investigation pages |
| P7 Operations | Simulator, notifications, reports, settings; no placeholders left |
| P8 Hardening | Security checklist, 14 end-to-end scenarios, accessibility, literal audit |
| P9 Delivery | README, `documentation/`, screenshots, fresh-clone test, final report |

Write the result to `docs/RESUME_AUDIT.md`: status per phase, evidence (command and result), broken items, and an ordered task list. Show me a short summary, then continue without waiting.

## 3. Database safety
The database may already hold seeded data.
- Never print `MONGODB_URI` or `.env` values.
- Never run `--reset`, drop a collection or delete data without my explicit yes.
- Run tests only against a database whose name ends in `_test`.
- Before seeding or writing, check read-only: document counts, duplicate business IDs, missing indexes, each counter is at least as high as the largest existing ID, at most one alert per transaction, active model files exist and match their stored hash.
- If a seed or training run was cut off, tell me what is inconsistent and propose a repair that keeps data. Experiments stuck in QUEUED or RUNNING may be marked FAILED.
- Model files are not in git. If one is missing, retrain; do not fake metrics.

## 4. How to work
- Fix BROKEN items first, then finish PARTIAL phases, then MISSING ones, in phase order.
- Keep working code. Do not re-scaffold, change the stack, rename things or rewrite a module for style.
- If existing code conflicts with the Master Prompt, fix it when it breaks a rule, security or a gate. Otherwise keep it and note it in `docs/DECISIONS.md`.
- Work in small steps: one endpoint plus its test plus its page. This limit can run out too.
- After each step: run its tests, update `docs/PROGRESS.md` with an exact **Resume here** line, and commit. Use `wip:` for unfinished work.
- At the end of a phase, run its full gate and record the real output.
- Run servers in a background terminal. Use commands that match my operating system.
- If the same fix fails twice, find the root cause before trying again.
- Pause only for the cases in Master Prompt §0.5.

## 5. Honesty
Never say something works unless you ran it. Never invent a metric, test result or screenshot. Do not weaken or delete a test to make it pass. If something cannot be finished, say so.

## 6. Finish line
Finish only when every item in Master Prompt §13.1 has evidence. Then write `docs/FINAL_REPORT.md` as described in §13.2.
