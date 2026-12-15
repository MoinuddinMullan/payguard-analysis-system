export const PAGE_HELP = {
  overview: {
    whatFor: 'Shows your payment health, top issues, and items needing review at a glance.',
    whatCanDo: [
      'Use the quick-action shortcuts to jump straight to a task in 1–2 clicks.',
      'Switch the time window in the top bar or open More details for extra breakdowns.',
    ],
    terms: [
      { label: 'Payments that went through', meaning: 'Successful ÷ (successful + failed). Pending and on-hold payments are excluded.' },
      { label: 'Payments to double-check', meaning: 'System alerts for review—never automatic fraud proof.' },
    ],
  },
  payments: {
    whatFor: 'Lets you look up any individual payment, see its timeline, and check its risk score.',
    whatCanDo: [
      'Filter by status, amount, or search by Payment ID or Customer ID.',
      'Click any payment row to open its full timeline and risk check.',
    ],
    terms: [
      { label: 'On hold for review', meaning: 'A payment paused automatically after a high-risk alert.' },
      { label: 'Risk level', meaning: '0–100 score from the active model; an indicator, not proof.' },
    ],
  },
  failures: {
    whatFor: 'Explains why payments are failing and highlights unusual failure spikes.',
    whatCanDo: [
      'Inspect the top reasons payments fail and click any insight to see those payments.',
      'Expand More details to view the 2-hour IST time grid and demo partner reliability.',
    ],
    terms: [
      { label: 'Failure rate', meaning: 'Failed payments divided by successful plus failed payments.' },
      { label: 'Reason not provided', meaning: 'The source record did not include a specific failure code.' },
    ],
  },
  fraud: {
    whatFor: 'Lists suspicious payments flagged by PayGuard models so analysts can review them.',
    whatCanDo: [
      'Click any row to see what stood out in the data.',
      'Analysts can score a single payment or open a review case.',
    ],
    terms: [
      { label: 'Worth a glance / Review soon / Review now', meaning: 'Plain bands set by your Risk Thresholds in Settings.' },
      { label: 'Unusual-behaviour score', meaning: '0–1 outlier score; completely separate from fraud probability.' },
    ],
  },
  cases: {
    whatFor: 'Lets authorized fraud analysts review evidence, add notes, and save a final decision.',
    whatCanDo: [
      'Select a case on the left, move it to In review, and write notes.',
      'Record Confirm as fraud or Not fraud (false alarm) with a short written reason.',
    ],
    terms: [
      { label: 'Not fraud (false alarm)', meaning: 'Clears the alert and restores the payment’s earlier status.' },
      { label: 'Confirm as fraud', meaning: 'Saves a human verdict in the permanent audit log; does not auto-retrain models.' },
    ],
  },
  customers: {
    whatFor: 'Shows anonymized customer payment patterns without storing personal names or card data.',
    whatCanDo: [
      'Spot customers with repeated failures or unusual device/spending activity.',
      'Click any Customer ID to view linked devices and recent payments.',
    ],
    terms: [
      { label: 'Anonymized ID', meaning: 'Privacy-safe ID (CUST-####) with coarse state/city only.' },
    ],
  },
  merchants: {
    whatFor: 'Compares reliability and double-check rates across demo merchants.',
    whatCanDo: [
      'Spot merchants failing more than usual compared with their category.',
      'Click a merchant row for failure-reason trends and top payment methods.',
    ],
    terms: [
      { label: 'Share of payments double-checked', meaning: 'Alerted payments divided by scored payments for that merchant.' },
    ],
  },
  monitoring: {
    whatFor: 'Control room for PayGuard’s built-in payment simulator and live alert scoring.',
    whatCanDo: [
      'Start, pause, or clear the simulated feed while testing alert thresholds.',
    ],
    terms: [
      { label: 'Simulated stream', meaning: 'Fictional demo payments only—never connected to a real bank or gateway.' },
    ],
  },
  reports: {
    whatFor: 'Creates clear executive summaries and downloadable CSV or PDF files.',
    whatCanDo: [
      'Pick a report type and time window, generate it, then download CSV or PDF.',
    ],
    terms: [
      { label: 'Recovery estimate', meaning: 'Uses your configured retry rate assumption, not a measured outcome.' },
    ],
  },
  notifications: {
    whatFor: 'Collects high-risk alerts, failure spikes, model updates, and system notices.',
    whatCanDo: [
      'Filter by Fraud, Failures, Models, or Unread, and jump straight to the matching page.',
    ],
    terms: [],
  },
  settings: {
    whatFor: 'Lets you manage your account and lets admins configure risk cut-offs and team access.',
    whatCanDo: [
      'Update your name, password, and notification preferences under Me.',
      'Admins can adjust risk bands, manage users, rotate the ingestion key, and view audit logs.',
    ],
    terms: [
      { label: 'Ingestion API key', meaning: 'Used only for demo transaction ingestion; never a real gateway key.' },
    ],
  },
  models: {
    whatFor: 'Advanced workbench to train, compare, and deploy demo fraud-scoring models.',
    whatCanDo: [
      'Review plain quality scores for the active model.',
      'Open Customize / More details to compare ROC/PR curves, features, or train new models.',
    ],
    terms: [
      { label: 'Fraud caught (Recall)', meaning: 'Share of demo fraud cases caught by the model.' },
      { label: 'Alerts that are right (Precision)', meaning: 'Share of flagged payments that were truly fraud.' },
    ],
  },
}
