import { ICONS } from '../utils/icons'
import { RISK_LABELS } from '../utils/labels'
import { getRiskBand } from '../utils/risk'

const RISK_STYLES = {
  LOW: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.shieldCheck, label: RISK_LABELS.LOW },
  MEDIUM: { cls: 'bg-warning-tint text-on-warning-tint', Icon: ICONS.warning, label: RISK_LABELS.MEDIUM },
  HIGH: { cls: 'bg-danger-tint text-on-danger-tint', Icon: ICONS.fraud, label: RISK_LABELS.HIGH },
  CRITICAL: { cls: 'bg-danger-tint text-on-danger-tint font-semibold', Icon: ICONS.critical, label: RISK_LABELS.CRITICAL },
}

export default function RiskBadge({ score, level, riskBands, showScore = true }) {
  if (score === null || score === undefined) {
    if (!level || level === 'UNSCORED') {
      return <span className="text-body-sm text-text-secondary tabular-nums">—</span>
    }
  }
  const resolvedLevel = (level || getRiskBand(score, riskBands)).toUpperCase()
  const cfg = RISK_STYLES[resolvedLevel] || RISK_STYLES.LOW
  const Icon = cfg.Icon
  return (
    <span
      title={`Risk indicator (${resolvedLevel}) — warning sign, not proof`}
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-sm font-label text-label-sm tabular-nums whitespace-nowrap ${cfg.cls}`}
    >
      <Icon size={13} aria-hidden="true" />
      <span>{showScore && score !== null && score !== undefined ? `${score} · ${cfg.label}` : cfg.label}</span>
    </span>
  )
}
