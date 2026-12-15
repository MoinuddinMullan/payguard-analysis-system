export function getRiskBand(score, riskBands = { medium_min: 40, high_min: 70, critical_min: 90 }) {
  if (score === null || score === undefined || !Number.isFinite(Number(score))) return 'UNSCORED'
  const n = Number(score)
  if (n >= Number(riskBands.critical_min ?? 90)) return 'CRITICAL'
  if (n >= Number(riskBands.high_min ?? 70)) return 'HIGH'
  if (n >= Number(riskBands.medium_min ?? 40)) return 'MEDIUM'
  return 'LOW'
}

export function getRiskBandLabels(riskBands = { medium_min: 40, high_min: 70, critical_min: 90 }) {
  const m = Number(riskBands.medium_min ?? 40)
  const h = Number(riskBands.high_min ?? 70)
  const c = Number(riskBands.critical_min ?? 90)
  return {
    LOW: `Low (0–${m - 1})`,
    MEDIUM: `Medium (${m}–${h - 1})`,
    HIGH: `High (${h}–${c - 1})`,
    CRITICAL: `Critical (${c}–100)`,
    UNSCORED: 'Unscored',
  }
}
