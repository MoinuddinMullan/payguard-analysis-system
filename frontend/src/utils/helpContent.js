export const PAGE_HELP = {
  overview: {
    whatFor: 'Shows if payments are healthy and points you to your next step.',
    whatCanDo: [
      'Use the big shortcut cards to jump straight to your task.',
      'Switch the date range at the top or open Full details for more charts.',
    ],
    terms: [
      { label: 'Payments that went through', meaning: 'Finished payments that succeeded. In-progress and on-hold payments are left out.' },
      { label: 'Payments to double-check', meaning: 'Flagged by the system for a look. Never proof of fraud.' },
    ],
  },
  payments: {
    whatFor: 'Lets you find any single payment and read its full story.',
    whatCanDo: [
      'Search by payment reference, customer, or merchant name.',
      'Click any row to see what happened and check its risk.',
    ],
    terms: [
      { label: 'On hold for review', meaning: 'Paused while a team member checks the payment.' },
      { label: 'Risk', meaning: 'A warning sign only, never proof of fraud.' },
    ],
  },
  failures: {
    whatFor: 'Shows why payments failed and which problems happen most often.',
    whatCanDo: [
      'Read the top failure bars and click a finding to see matching payments.',
      'Open Show more to see failure trends over time and partner reliability.',
    ],
    terms: [
      { label: 'Payments that failed', meaning: 'Failed share of finished payments. In-progress payments are left out.' },
      { label: 'Reason not provided', meaning: 'The payment record did not include a reason code.' },
    ],
  },
  fraud: {
    whatFor: 'Lists payments held for review so the team can inspect them.',
    whatCanDo: [
      'Click any row to see what stood out.',
      'Click Review now to open the review cases queue.',
    ],
    terms: [
      { label: 'Risk guide', meaning: 'Looks normal, Worth a glance, Review soon, Review now.' },
      { label: 'Unusual behaviour', meaning: 'How different a payment looks from normal. Not a fraud chance.' },
    ],
  },
  cases: {
    whatFor: 'Lets authorized team members inspect flagged payments and save a final decision.',
    whatCanDo: [
      'Pick a payment on the left, read what stood out, and leave a note.',
      'Choose Confirm as fraud or Not fraud with a short written reason.',
    ],
    terms: [
      { label: 'Not fraud (false alarm)', meaning: 'Clears the alert and returns the payment to its earlier status.' },
      { label: 'Confirm as fraud', meaning: 'Saves your human decision permanently in activity history.' },
    ],
  },
  customers: {
    whatFor: 'Shows privacy-safe customer activity with no personal names or card details.',
    whatCanDo: [
      'Spot customers with unusual activity or repeated failures.',
      'Click any row to open their summary.',
    ],
    terms: [
      { label: 'Privacy-safe reference', meaning: 'We show only a reference number and city or state.' },
    ],
  },
  merchants: {
    whatFor: 'Compares how reliably payments go through at each demo store.',
    whatCanDo: [
      'Spot stores that are failing more than usual.',
      'Click any store to see why its payments failed.',
    ],
    terms: [
      { label: 'Failing more than usual', meaning: 'More failures than similar stores in the same category.' },
    ],
  },
  monitoring: {
    whatFor: 'Shows sample demo payments arriving live so you can test risk checks.',
    whatCanDo: [
      'Press Start or Pause to control the demo payment feed.',
    ],
    terms: [
      { label: 'Demo payments', meaning: 'Sample data only. Never connected to any real bank.' },
    ],
  },
  reports: {
    whatFor: 'Builds plain summaries you can download as CSV or PDF.',
    whatCanDo: [
      'Pick a date range, pick a report type, and click Download.',
    ],
    terms: [
      { label: 'Demo data notice', meaning: 'Reports use demo data and clearly mark every estimate.' },
    ],
  },
  notifications: {
    whatFor: 'Collects updates that need action or share workspace news.',
    whatCanDo: [
      'Switch between Needs action, Updates, and Everything, or mark items read.',
    ],
    terms: [],
  },
  settings: {
    whatFor: 'Lets you update your account and lets admins set workspace risk levels.',
    whatCanDo: [
      'Update your name, password, and notification alerts under My account.',
      'Admins can choose Relaxed, Balanced, or Strict presets and manage team access.',
    ],
    terms: [
      { label: 'Connect another system', meaning: 'Key for sending demo payments from another app. Not a real bank.' },
    ],
  },
  models: {
    whatFor: 'Advanced screen showing how well fraud detection worked on demo data.',
    whatCanDo: [
      'Read the plain summary sentences for the active check.',
      'Open Full details to compare charts, scores, or run new tests.',
    ],
    terms: [
      { label: 'How much fraud it catches', meaning: 'Out of 100 demo fraud cases, how many the check caught.' },
      { label: 'How often alerts are right', meaning: 'Out of 100 alerts, how many turned out to be fraud.' },
    ],
  },
}
