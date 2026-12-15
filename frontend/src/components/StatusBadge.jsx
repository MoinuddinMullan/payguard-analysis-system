import { ICONS } from '../utils/icons'
import { CASE_STATUS_LABELS, STATUS_LABELS } from '../utils/labels'

const BADGE_STYLES = {
  SUCCESS: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.check, label: STATUS_LABELS.SUCCESS },
  DEPLOYED: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.check, label: 'Active' },
  ACTIVE: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.check, label: 'Active' },
  READY: { cls: 'bg-info-tint text-on-info-tint', Icon: ICONS.info, label: 'Ready' },
  COMPLETED: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.check, label: 'Done' },
  FAILED: { cls: 'bg-danger-tint text-on-danger-tint', Icon: ICONS.error, label: STATUS_LABELS.FAILED },
  CONFIRMED_FRAUD: { cls: 'bg-danger-tint text-on-danger-tint', Icon: ICONS.critical, label: CASE_STATUS_LABELS.CONFIRMED_FRAUD },
  CRITICAL: { cls: 'bg-danger-tint text-on-danger-tint', Icon: ICONS.critical, label: 'Urgent' },
  HIGH: { cls: 'bg-warning-tint text-on-warning-tint', Icon: ICONS.warning, label: 'High' },
  PENDING: { cls: 'bg-info-tint text-on-info-tint', Icon: ICONS.clock, label: STATUS_LABELS.PENDING },
  RUNNING: { cls: 'bg-info-tint text-on-info-tint', Icon: ICONS.clock, label: 'Running' },
  QUEUED: { cls: 'bg-info-tint text-on-info-tint', Icon: ICONS.clock, label: 'Waiting' },
  FLAGGED: { cls: 'bg-warning-tint text-on-warning-tint', Icon: ICONS.warning, label: STATUS_LABELS.FLAGGED },
  OPEN: { cls: 'bg-warning-tint text-on-warning-tint', Icon: ICONS.shieldQuestion, label: CASE_STATUS_LABELS.OPEN },
  ASSIGNED: { cls: 'bg-info-tint text-on-info-tint', Icon: ICONS.info, label: CASE_STATUS_LABELS.ASSIGNED },
  UNDER_REVIEW: { cls: 'bg-purple-tint text-on-purple-tint', Icon: ICONS.clock, label: CASE_STATUS_LABELS.UNDER_REVIEW },
  FALSE_POSITIVE: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.shieldCheck, label: CASE_STATUS_LABELS.FALSE_POSITIVE },
  CLOSED: { cls: 'bg-surface text-text-secondary border border-border-subtle', Icon: ICONS.check, label: CASE_STATUS_LABELS.CLOSED },
  MEDIUM: { cls: 'bg-warning-tint text-on-warning-tint', Icon: ICONS.warning, label: 'Medium' },
  LOW: { cls: 'bg-teal-tint text-on-teal-tint', Icon: ICONS.info, label: 'Low' },
  INFO: { cls: 'bg-info-tint text-on-info-tint', Icon: ICONS.info, label: 'Info' },
  NOT_DEPLOYABLE: { cls: 'bg-surface text-text-secondary border border-border-subtle', Icon: ICONS.info, label: 'Offline analysis only' },
}

export default function StatusBadge({ status, labelOverride }) {
  const key = String(status || '').toUpperCase()
  const cfg = BADGE_STYLES[key] || {
    cls: 'bg-surface text-text-secondary border border-border-subtle',
    Icon: ICONS.info,
    label: status || '—',
  }
  const Icon = cfg.Icon
  return (
    <span
      title={key ? `Status: ${key}` : undefined}
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-sm font-label text-label-sm whitespace-nowrap ${cfg.cls}`}
    >
      <Icon size={13} aria-hidden="true" />
      <span>{labelOverride || cfg.label}</span>
    </span>
  )
}
