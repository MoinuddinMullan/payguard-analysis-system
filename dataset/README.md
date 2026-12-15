# PayGuard Datasets

## 1. Synthetic Demo Dataset (`synthetic_demo`)

PayGuard uses a deterministic, rule-controlled synthetic generator (`backend/app/data_gen/generator.py` & `profiles.py`) rather than external Kaggle card datasets because public benchmarks (such as PaySim or European credit-card PCA tables) omit merchant catalogs, Indian payment rails (UPI, cards, wallets, net banking), device fingerprints, and payment failure reasons.

### Schema & Defaults
- **CLI:** `cd backend && .\.venv\Scripts\python.exe -m scripts.generate_demo_data --size 30000 --days 60 --seed 42 [--to-csv ..\dataset\payguard_synthetic.csv | --to-db]`
- **Provenance fields:** Every row carries `data_source="synthetic_demo"` and `label_source="synthetic_generator"` (never real consumer, merchant, or banking data).
- **Scale & Entities:**
  - `size`: default `30,000` over `60` days (`--size full` generates `142,850` rows; MongoDB Atlas M0 free tier holds 512 MB, so `30,000` is the recommended seeded demo footprint).
  - **Merchants:** 40 fictional Indian merchants across 5 categories (`E-Commerce`, `Grocery`, `Travel`, `Food Delivery`, `Electronics`), led by featured seeds `MRC-101 UrbanCart`, `MRC-102 QuickMart`, `MRC-104 TravelNest`, `MRC-106 FoodSquare`, `MRC-108 TechHub`.
  - **Providers (fictional, `D-02`):** `DemoPay Core`, `Demo UPI Switch`, `Demo NetBank Direct`, `Demo Wallet Hub`, `Demo Card Network` (`Demo Bank`).
  - **Timestamps:** Generated along an IST diurnal traffic curve (peaks 11:00–14:00 and 19:00–22:00 IST) and stored in UTC.

### Independent Fraud & Failure Generation Order (Domain Rule 1)
1. **Transaction Context:** Select customer, merchant, payment method, device (`DEV-XXXX-YY`), INR amount, and timestamp.
2. **Fraud Process (~1.8% positive rate):** Injects 5 behavioural patterns independently of transaction status — velocity burst, unseen device + elevated ticket, rapid geo-jump across states, card-testing probe + follow-up, and new account high-value purchase — plus 6% "hard" unpatterned fraud and 1.5% benign mimicry so models are non-trivially calibrated.
3. **Failure Process (~4.8% failed, ~0.7% pending):** Models `INSUFFICIENT_FUNDS`, evening IST `UPI` `NETWORK_ERROR` uplifts, elevated `Demo NetBank Direct` errors (including one deterministic 4-hour outage window), `LIMIT_EXCEEDED`, `INVALID_DETAILS`, synthetic `latency_ms`, and ~3% missing `failure_reason` (`null` -> rendered as `Unspecified`).
4. **No-Shortcut Self-Check:** Enforced inside `generator.py::self_check_demo`: checks ID uniqueness, non-negative amounts, `[0.5%, 5.0%]` fraud rates inside both `SUCCESS` and `FAILED` subsets, and confirms a univariate model trained strictly on `transaction_status` scores `PR-AUC < 0.10`.

## 2. Sample Import CSV (`dataset/sample/invalid_rows_demo.csv`)

`dataset/sample/invalid_rows_demo.csv` contains 6 sample rows intentionally mixing valid transactions, duplicate `transaction_id`, negative amount (`-450.00`), malformed timestamp (`not-a-timestamp`), unsupported status (`UNKNOWN_STATUS`), and a valid `FAILED` transaction with blank `failure_reason` for testing and demonstrating `POST /api/transactions/upload` and downloadable error CSVs.

## 3. Limitations
- Model metrics evaluated on `synthetic_demo` validate engineering, temporal splitting, calibration, and feature parity — **not** real-world financial fraud rates.
- Analyst-confirmed labels (`label_source="analyst_confirmed"`) carry selection bias because only alerted transactions undergo human review.
