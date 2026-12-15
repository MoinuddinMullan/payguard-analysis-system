# PayGuard Plain-Language Glossary

> Generated directly from `frontend/src/utils/labels.js`. Do not edit by hand.

## Dashboard Terms

| Friendly Label | Technical Term | Tooltip Explanation |
|---|---|---|
| Payments that went through | Success Rate | We count payments that finished. In-progress and on-hold payments are left out. |
| Payments that failed | Failure Rate | Failed share of finished payments. In-progress and on-hold payments are left out. |
| Payments to double-check | Potential Fraud Alerts | Flagged by the system for a look. Not confirmed fraud. |
| Fraud confirmed by a person | Confirmed Fraud Cases | Only counts decisions saved by a team member. |
| On hold for review | FLAGGED | Paused until a team member reviews the payment. |
| In progress | PENDING | Waiting for a final payment result. |
| Risk | Risk Score (0–100) | A warning sign, not proof of fraud. |
| Risk levels | Low / Medium / High / Critical | Looks normal, Worth a glance, Review soon, Review now. Set in Workspace settings. |
| Unusual behaviour | Anomaly score (0–1) | How different a payment looks from normal. Not a fraud chance. |
| What stood out | Top contributing factors | Patterns noticed in the data, not proven causes. |
| Failing more than usual | Elevated Failure Rate | More failures than similar businesses in the same category. |
| Payments we double-checked | Fraud Alert Rate | Share of checked payments held for review. Not confirmed fraud. |
| Busiest times for failures | Hourly Failure Heatmap | Darker blocks show times of day when more payments fail. |
| Payment partners | Provider Performance | Fictional demo payment partners; never connected to real banks. |
| Not fraud (false alarm) | Mark False Positive | Clears the alert and puts the payment back as it was. |
| Confirm as fraud | Confirm Fraud | Saves your decision permanently. Does not retrain detection tools automatically. |
| How often its alerts are right | Precision | Out of every 100 flagged payments, how many were truly fraud. |
| How much fraud it catches | Recall | Out of all demo fraud, how much the check caught. |
| Overall balance | F1 | Balances catching fraud with avoiding false alarms. |
| Ranking quality | ROC-AUC | How well riskier payments rank above safer payments. |
| Fraud-finding quality | PR-AUC | Single quality score when fraud cases are rare. |
| Probability accuracy | Brier score | How accurate the risk numbers are. Lower is better. |
| Right and wrong calls | Confusion matrix | Counts of correct flags, missed fraud, and false alarms. |
| Alert sensitivity | Decision threshold | How high a score must be before PayGuard flags it. |
| Tested on newer payments than it learned from | Time-based split | Learns from older history and checks on newer payments. |

## Payment Statuses

| Raw Enum | Friendly Label |
|---|---|
| SUCCESS | Went through |
| FAILED | Failed |
| PENDING | In progress |
| FLAGGED | On hold for review |

## Failure Reasons

| Raw Code | Friendly Label |
|---|---|
| NETWORK_ERROR | Network problem |
| TIMEOUT | Took too long |
| INSUFFICIENT_FUNDS | Not enough balance |
| BANK_SERVER_ERROR | Bank system error |
| LIMIT_EXCEEDED | Limit exceeded |
| INVALID_DETAILS | Wrong details entered |
| Unspecified | Reason not provided |
| null | Reason not provided |

## Risk Levels

| Raw Level | Friendly Label |
|---|---|
| LOW | Looks normal |
| MEDIUM | Worth a glance |
| HIGH | Review soon |
| CRITICAL | Review now |
