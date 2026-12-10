# PayGuard — Engineering & Design Decisions

Decisions beyond Master Prompt §2 (`D-01`–`D-32`), recorded as one-line entries (decision, reason, alternative rejected).

- **Stitch HTML verification (Phase 0)**: All 13 Stitch HTML screens share the exact same `tailwind.config` block (no diffs across screens); `§8.8` summaries match all 13 screens cleanly, with `D-01`–`D-32` governing all deliberate deviations. Alternative rejected: building separate theme variants per screen.
- **Direct `bcrypt` + `PyJWT` (Phase 0/1)**: Use `bcrypt==5.1.0` directly and `PyJWT==2.15.1` instead of `passlib` + `python-jose`, because `passlib` 1.7.x is unmaintained and incompatible with `bcrypt>=5` (§6.2) and `PyJWT` is actively maintained (§3.6). Alternative rejected: pinning `bcrypt<5` with `passlib`.
- **Defer live Atlas gate checks until `MONGODB_URI` is added (Phase 0)**: Per user instruction to create `.env` with `MONGODB_URI` to be added afterwards and proceed building the full project, `backend/.env` and `frontend/.env` were created with a generated `JWT_SECRET` and blank `MONGODB_URI`; live DB checks are tracked under Known Issues in `docs/PROGRESS.md` while unit/ML/frontend/offline checks run continuously.
