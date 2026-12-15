import { formatINR, formatINRCompact } from '../utils/format'

export default function Money({ value, decimals = 0, compact = false, className = '' }) {
  const text = compact ? formatINRCompact(value) : formatINR(value, decimals)
  return <span className={`tabular-nums ${className}`}>{text}</span>
}
