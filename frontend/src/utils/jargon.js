export const BANNED_SIMPLE_TERMS = [
  { id: 'anomaly', label: 'anomaly', re: /\banomal(?:y|ies)\b/i },
  { id: 'roc', label: 'ROC', re: /\broc(?:[- ]auc)?\b/i },
  { id: 'auc', label: 'AUC / PR-AUC', re: /\b(?:pr[- ])?auc\b/i },
  { id: 'f1', label: 'F1', re: /\bf1(?:[- ]score)?\b/i },
  { id: 'brier', label: 'Brier', re: /\bbrier\b/i },
  { id: 'precision', label: 'precision', re: /\bprecision\b/i },
  { id: 'recall', label: 'recall', re: /\brecall\b/i },
  { id: 'confusion_matrix', label: 'confusion matrix', re: /\bconfusion matrix\b/i },
  { id: 'threshold', label: 'threshold', re: /\bthresholds?\b/i },
  { id: 'calibration', label: 'calibration', re: /\bcalibrat(?:ion|ed|e)\b/i },
  { id: 'split', label: 'split', re: /\bsplits?\b/i },
  { id: 'resampling', label: 'resampling', re: /\bresampl(?:ing|ed|e)\b/i },
  { id: 'heatmap', label: 'heatmap', re: /\bheatmap\b/i },
  {
    id: 'raw_enum',
    label: 'raw enum',
    re: /\b(?:FLAGGED|PENDING|CONFIRMED_FRAUD|FALSE_POSITIVE|UNDER_REVIEW|INSUFFICIENT_FUNDS|BANK_SERVER_ERROR|NETWORK_ERROR|LIMIT_EXCEEDED|INVALID_DETAILS|CRITICAL_FRAUD|FAILURE_SPIKE|ML_MODEL|DATA_IMPORT)\b/,
  },
  { id: 'jti', label: 'jti', re: /\bjti\b/i },
  { id: 'utc', label: 'UTC', re: /\bUTC\b/ },
  { id: 'jwt', label: 'JWT', re: /\bJWT\b/ },
  { id: 'api', label: 'API', re: /\bAPI\b/ },
  { id: 'ingest', label: 'ingest', re: /\bingest(?:ion|ing|ed)?\b/i },
  { id: 'formula_div', label: 'formula (÷ or SUCCESS + FAILED)', re: /÷|\(SUCCESS\s*\+\s*FAILED\)/i },
  { id: 'raw_id', label: 'raw system ID (TXN-/CASE-/CUST-/MRC-/DEV-/ALT-)', re: /\b(?:TXN|CUST|MRC|DEV|CASE|ALT)-[A-Za-z0-9]+/ },
  { id: 'ist', label: 'IST', re: /\bIST\b/ },
  { id: 'sla', label: 'SLA', re: /\bSLA\b/ },
]

export function findJargonHits(text) {
  if (!text) return []
  const lines = String(text)
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
  const hits = []
  for (const line of lines) {
    for (const rule of BANNED_SIMPLE_TERMS) {
      if (rule.re.test(line)) {
        hits.push({ id: rule.id, term: rule.label, line: line.slice(0, 140) })
      }
    }
  }
  return hits
}
