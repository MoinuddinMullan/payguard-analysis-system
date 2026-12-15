import { formatDelta } from '../utils/format'
import { ICONS } from '../utils/icons'
import Term from './Term'

export default function KpiCard({
  label,
  termKey,
  value,
  deltaPct,
  invertDelta = false,
  subtitle,
  tone = 'default',
  onClick,
  children,
}) {
  const delta = deltaPct !== undefined ? formatDelta(deltaPct, { invert: invertDelta }) : null
  const deltaStyle =
    delta?.tone === 'positive'
      ? 'bg-teal-tint text-on-teal-tint'
      : delta?.tone === 'danger'
        ? 'bg-danger-tint text-on-danger-tint'
        : 'bg-surface text-text-secondary'

  const valueColor =
    tone === 'danger'
      ? 'text-on-danger-tint'
      : tone === 'warning'
        ? 'text-on-warning-tint'
        : tone === 'success'
          ? 'text-on-teal-tint'
          : 'text-text-primary'

  const Tag = onClick ? 'button' : 'article'
  return (
    <Tag
      data-kpi="true"
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      className={`text-left bg-card border border-border-subtle rounded-md p-5 shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col justify-between gap-2 ${
        onClick ? 'hover:border-border-active transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-2 w-full">
        <span className="font-label text-label-md text-text-secondary">
          {termKey ? <Term termKey={termKey} label={label} /> : label}
        </span>
        {delta && deltaPct !== null && deltaPct !== undefined && (
          <span className={`inline-flex items-center gap-0.5 px-2 py-0.5 rounded-sm font-label text-label-sm tabular-nums ${deltaStyle}`}>
            {delta.direction === 'up' && <ICONS.arrowUp size={13} aria-hidden="true" />}
            {delta.direction === 'down' && <ICONS.arrowDown size={13} aria-hidden="true" />}
            <span>{delta.text}</span>
          </span>
        )}
      </div>
      <div className={`font-metric text-metric-lg tabular-nums ${valueColor}`}>{value ?? '—'}</div>
      {children}
      {subtitle && <div className="text-body-sm text-text-secondary">{subtitle}</div>}
    </Tag>
  )
}
