# PayGuard

PayGuard is a full-stack payment-failure and fraud-pattern analytics platform. It is built with React/Vite/Tailwind, FastAPI/PyMongo, MongoDB, and scikit-learn. All demo records and labels are synthetic.

## Prerequisites

- Windows or another supported development OS
- Node.js 20+
- Python 3.12+
- MongoDB Atlas URI with network access

## Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
cd ..\frontend
npm ci
copy .env.example .env
```

Set `MONGODB_URI` in `backend/.env` locally. Do not commit or print it.

## Run

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.check_db
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m scripts.seed_all --skip-ml
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`; API docs are at `http://127.0.0.1:8000/docs` in development.

## Demo accounts

- `admin` — PayGuard platform administrator.
- `PayGuard Demo` — Demo company account with synthetic data and demo-only ML training data.

Company accounts use their company name as the sign-in username. Passwords are read from `SEED_PASSWORD_ADMIN` and `SEED_PASSWORD_COMPANY`; demo passwords must not be committed or printed.

## Synthetic data

Generate and train locally:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.generate_demo_data --size 30000 --days 60 --seed 42 --to-csv ..\dataset\payguard_synthetic.csv
.\.venv\Scripts\python.exe -m scripts.train_model --csv ..\dataset\payguard_synthetic.csv --model-dir .\models
```

The generator label is independent of payment status. Fraud scores are risk indicators only; a human disposition is required for fraud confirmation.

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm run check
```

Integration tests require `MONGODB_URI` and `MONGODB_TEST_DATABASE` ending in `_test`.

## Documentation

- [Architecture](documentation/architecture.md)
- [Database schema](documentation/database_schema.md)
- [API documentation](documentation/api_documentation.md)
- [ML methodology](documentation/ml_methodology.md)
- [Testing](documentation/testing.md)
- [Demo guide](documentation/demo_guide.md)
- [Plain-language glossary](documentation/glossary.md)
- [Simplification report](docs/SIMPLIFY_REPORT.md)
