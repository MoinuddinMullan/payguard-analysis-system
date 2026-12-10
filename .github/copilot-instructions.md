# PayGuard: always-on rules

- This is a partly built project. Do not start again from zero.
- At the start of a session read `docs/PROGRESS.md` and `PayGuard_Copilot_Resume_Prompt.md`. Build details are in `PayGuard_Antigravity_Master_Prompt.md` and `PayGuard_Project_Requirements.md`.
- Never print or commit `.env` values. Never reset or delete database data without asking.
- A failed payment is not fraud. Never derive `is_fraud` from status or failure reason. A model never confirms fraud.
- The backend enforces roles on every protected route.
- No hard-coded KPIs or metrics. Label synthetic and simulated data.
- Never claim something works without running it.
- After each small step: test, update `docs/PROGRESS.md`, commit.
