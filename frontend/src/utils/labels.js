export const STATUS_LABELS = {
  SUCCESS: 'Went through',
  FAILED: 'Failed',
  PENDING: 'In progress',
  FLAGGED: 'On hold for review',
}

export const FAILURE_REASON_LABELS = {
  NETWORK_ERROR: 'Network problem',
  TIMEOUT: 'Took too long',
  INSUFFICIENT_FUNDS: 'Not enough balance',
  BANK_SERVER_ERROR: 'Bank system error',
  LIMIT_EXCEEDED: 'Limit exceeded',
  INVALID_DETAILS: 'Wrong details entered',
  Unspecified: 'Reason not provided',
  null: 'Reason not provided',
}

export const RISK_LABELS = {
  LOW: 'Looks normal',
  MEDIUM: 'Worth a glance',
  HIGH: 'Review soon',
  CRITICAL: 'Review now',
}

export const CASE_STATUS_LABELS = {
  OPEN: 'Waiting for review',
  ASSIGNED: 'Assigned',
  UNDER_REVIEW: 'In review',
  CONFIRMED_FRAUD: 'Confirmed fraud',
  FALSE_POSITIVE: 'Not fraud (false alarm)',
  CLOSED: 'Closed',
}

export const DISPOSITION_LABELS = {
  CONFIRMED_FRAUD: 'Confirm as fraud',
  FALSE_POSITIVE: 'Not fraud (false alarm)',
}

export const ENUM_LABELS = {
  ROLES: {
    admin: 'Admin',
    company: 'Company',
  },
  PAYMENT_METHODS: {
    UPI: 'UPI',
    CREDIT_CARD: 'Credit card',
    DEBIT_CARD: 'Debit card',
    WALLET: 'Wallet',
    NET_BANKING: 'Net banking',
  },
  TRANSACTION_STATUSES: STATUS_LABELS,
  FAILURE_REASONS: {
    NETWORK_ERROR: FAILURE_REASON_LABELS.NETWORK_ERROR,
    TIMEOUT: FAILURE_REASON_LABELS.TIMEOUT,
    INSUFFICIENT_FUNDS: FAILURE_REASON_LABELS.INSUFFICIENT_FUNDS,
    BANK_SERVER_ERROR: FAILURE_REASON_LABELS.BANK_SERVER_ERROR,
    LIMIT_EXCEEDED: FAILURE_REASON_LABELS.LIMIT_EXCEEDED,
    INVALID_DETAILS: FAILURE_REASON_LABELS.INVALID_DETAILS,
  },
  MERCHANT_CATEGORIES: {
    'E-Commerce': 'Online shopping',
    Grocery: 'Groceries',
    Travel: 'Travel & bookings',
    'Food Delivery': 'Food delivery',
    Electronics: 'Electronics',
  },
  DEVICE_TYPES: {
    ANDROID: 'Android phone',
    IOS: 'iPhone',
    DESKTOP_WEB: 'Desktop browser',
  },
  DATA_SOURCES: {
    original: 'Original dataset',
    synthetic_demo: 'Demo data',
    imported: 'Uploaded file',
    simulator: 'Live demo feed',
    gateway_sync: 'Your payment gateway',
    csv_upload: 'Uploaded file',
    ingest_api: 'Sent to PayGuard',
  },
  LABEL_SOURCES: {
    synthetic_generator: 'Demo generator',
    analyst_confirmed: 'Analyst decision',
    imported_dataset: 'Uploaded file',
  },
  RISK_LEVELS: RISK_LABELS,
  ALERT_SOURCES: {
    supervised: 'Risk score alert',
    anomaly: 'Unusual behaviour',
    manual: 'Opened by team',
  },
  CASE_STATUSES: CASE_STATUS_LABELS,
  PRIORITIES: {
    CRITICAL: 'Urgent',
    HIGH: 'High',
    MEDIUM: 'Normal',
    LOW: 'Low',
  },
  DISPOSITIONS: DISPOSITION_LABELS,
  NOTIFICATION_CATEGORIES: {
    CRITICAL_FRAUD: 'Fraud',
    FAILURE_SPIKE: 'Failures',
    ML_MODEL: 'Models',
    INVESTIGATION: 'Cases',
    DATA_IMPORT: 'File uploads',
    MONITORING: 'Live feed',
    SYSTEM: 'System',
  },
  SEVERITIES: {
    CRITICAL: 'Urgent',
    HIGH: 'High',
    MEDIUM: 'Medium',
    INFO: 'Info',
  },
  REPORT_TYPES: {
    DAILY_TRANSACTION_SUMMARY: 'Daily payments summary',
    MONTHLY_PAYMENT_PERFORMANCE: 'Monthly payment health',
    PAYMENT_FAILURE_ANALYSIS: 'Why payments failed',
    FRAUD_INVESTIGATION_SUMMARY: 'Fraud review summary',
    MERCHANT_PERFORMANCE: 'Merchant reliability report',
    CUSTOMER_BEHAVIOUR: 'Customer activity summary',
    ML_MODEL_EVALUATION: 'Fraud detection quality report',
  },
}

export const REPORT_FRIENDLY_DESCRIPTIONS = {
  DAILY_TRANSACTION_SUMMARY: 'Totals, went-through counts, and top problems for the day.',
  MONTHLY_PAYMENT_PERFORMANCE: 'Payment volume and reliability across partners and methods.',
  PAYMENT_FAILURE_ANALYSIS: 'Where payments failed and what might recover on retry.',
  FRAUD_INVESTIGATION_SUMMARY: 'Payments double-checked, open cases, and human review outcomes.',
  MERCHANT_PERFORMANCE: 'Which merchants did well and which failed more than usual.',
  CUSTOMER_BEHAVIOUR: 'Privacy-safe customer counts, repeat failures, and unusual activity.',
  ML_MODEL_EVALUATION: 'Plain summary of how well alerts matched past demo cases.',
}

export const GLOSSARY = {
  successRate: {
    label: 'Payments that went through',
    technical: 'Success Rate',
    tooltip: 'We count payments that finished. In-progress and on-hold payments are left out.',
  },
  failureRate: {
    label: 'Payments that failed',
    technical: 'Failure Rate',
    tooltip: 'Failed share of finished payments. In-progress and on-hold payments are left out.',
  },
  potentialFraudAlerts: {
    label: 'Payments to double-check',
    technical: 'Potential Fraud Alerts',
    tooltip: 'Flagged by the system for a look. Not confirmed fraud.',
  },
  confirmedFraudCases: {
    label: 'Fraud confirmed by a person',
    technical: 'Confirmed Fraud Cases',
    tooltip: 'Only counts decisions saved by a team member.',
  },
  flagged: {
    label: 'On hold for review',
    technical: 'FLAGGED',
    tooltip: 'Paused until a team member reviews the payment.',
  },
  pending: {
    label: 'In progress',
    technical: 'PENDING',
    tooltip: 'Waiting for a final payment result.',
  },
  riskScore: {
    label: 'Risk',
    technical: 'Risk Score (0–100)',
    tooltip: 'A warning sign, not proof of fraud.',
  },
  riskBands: {
    label: 'Risk levels',
    technical: 'Low / Medium / High / Critical',
    tooltip: 'Looks normal, Worth a glance, Review soon, Review now. Set in Workspace settings.',
  },
  anomalyScore: {
    label: 'Unusual behaviour',
    technical: 'Anomaly score (0–1)',
    tooltip: 'How different a payment looks from normal. Not a fraud chance.',
  },
  topFactors: {
    label: 'What stood out',
    technical: 'Top contributing factors',
    tooltip: 'Patterns noticed in the data, not proven causes.',
  },
  elevatedFailureRate: {
    label: 'Failing more than usual',
    technical: 'Elevated Failure Rate',
    tooltip: 'More failures than similar businesses in the same category.',
  },
  fraudAlertRate: {
    label: 'Payments we double-checked',
    technical: 'Fraud Alert Rate',
    tooltip: 'Share of checked payments held for review. Not confirmed fraud.',
  },
  failureHeatmap: {
    label: 'Busiest times for failures',
    technical: 'Hourly Failure Heatmap',
    tooltip: 'Darker blocks show times of day when more payments fail.',
  },
  providerPerformance: {
    label: 'Payment partners',
    technical: 'Provider Performance',
    tooltip: 'Fictional demo payment partners; never connected to real banks.',
  },
  markFalsePositive: {
    label: 'Not fraud (false alarm)',
    technical: 'Mark False Positive',
    tooltip: 'Clears the alert and puts the payment back as it was.',
  },
  confirmFraud: {
    label: 'Confirm as fraud',
    technical: 'Confirm Fraud',
    tooltip: 'Saves your decision permanently. Does not retrain detection tools automatically.',
  },
  precision: {
    label: 'How often its alerts are right',
    technical: 'Precision',
    tooltip: 'Out of every 100 flagged payments, how many were truly fraud.',
  },
  recall: {
    label: 'How much fraud it catches',
    technical: 'Recall',
    tooltip: 'Out of all demo fraud, how much the check caught.',
  },
  f1: {
    label: 'Overall balance',
    technical: 'F1',
    tooltip: 'Balances catching fraud with avoiding false alarms.',
  },
  rocAuc: {
    label: 'Ranking quality',
    technical: 'ROC-AUC',
    tooltip: 'How well riskier payments rank above safer payments.',
  },
  prAuc: {
    label: 'Fraud-finding quality',
    technical: 'PR-AUC',
    tooltip: 'Single quality score when fraud cases are rare.',
  },
  brierScore: {
    label: 'Probability accuracy',
    technical: 'Brier score',
    tooltip: 'How accurate the risk numbers are. Lower is better.',
  },
  confusionMatrix: {
    label: 'Right and wrong calls',
    technical: 'Confusion matrix',
    tooltip: 'Counts of correct flags, missed fraud, and false alarms.',
  },
  decisionThreshold: {
    label: 'Alert sensitivity',
    technical: 'Decision threshold',
    tooltip: 'How high a score must be before PayGuard flags it.',
  },
  timeBasedSplit: {
    label: 'Tested on newer payments than it learned from',
    technical: 'Time-based split',
    tooltip: 'Learns from older history and checks on newer payments.',
  },
}

export function getEnumLabel(group, value, fallback = '—') {
  if (value === null || value === undefined || value === '') return fallback
  const map = ENUM_LABELS[group]
  return (map && map[value]) || String(value)
}

export function friendlyStatus(status) {
  return STATUS_LABELS[String(status || '').toUpperCase()] || status || '—'
}

export function friendlyReason(reason) {
  if (!reason) return FAILURE_REASON_LABELS.Unspecified
  return FAILURE_REASON_LABELS[reason] || String(reason).replace(/_/g, ' ')
}

export function friendlyRisk(level) {
  if (!level || level === 'UNSCORED') return 'Not checked yet'
  return RISK_LABELS[String(level).toUpperCase()] || level
}

export function friendlyAnomalyBand(score) {
  if (score === null || score === undefined || Number.isNaN(Number(score))) return '—'
  const n = Number(score)
  if (n >= 0.7) return 'High'
  if (n >= 0.4) return 'Medium'
  return 'Low'
}

export function plainTextCleanup(text) {
  if (!text) return ''
  return String(text)
    .replace(/\bUNDER_REVIEW\b/g, 'In review')
    .replace(/\bCONFIRMED_FRAUD\b/g, 'Confirmed fraud')
    .replace(/\bFALSE_POSITIVE\b/g, 'Not fraud (false alarm)')
    .replace(/\bFLAGGED\b/g, 'On hold for review')
    .replace(/\bPENDING\b/g, 'In progress')
    .replace(/\bCRITICAL fraud alert on\b/gi, 'Urgent check needed for')
    .replace(/\bTXN-(\w+)\b/g, 'Payment #$1')
    .replace(/\bCASE-(\w+)\b/g, 'Case #$1')
    .replace(/\bCUST-(\w+)\b/g, 'Customer #$1')
    .replace(/\bMRC-(\w+)\b/g, 'Merchant #$1')
    .replace(/\bALT-(\w+)\b/g, 'Alert #$1')
    .replace(/\bDEV-([A-Za-z0-9]+)(?:-[A-Za-z0-9]+)?\b/g, 'Device #$1')
    .replace(/\bsynthetic_demo\b/gi, 'Demo data')
    .replace(/\bmean \+ 2σ threshold of\b/gi, 'usual upper limit of')
    .replace(/\bthresholds?\b/gi, 'limit')
    .replace(/\b(\d+)\/(\d+)\s*txns\b/gi, '$1 out of $2 payments')
    .replace(/\s*\(IST\)/g, '')
    .replace(/\bIST\b/g, '')
    .replace(/\bUTC\b/g, '')
    .replace(/\s{2,}/g, ' ')
    .trim()
}
