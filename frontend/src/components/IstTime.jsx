import { formatIST, formatISTTimeOnly } from '../utils/format'

export default function IstTime({ value, timeOnly = false, withSeconds = false, className = '' }) {
  const text = timeOnly ? formatISTTimeOnly(value) : formatIST(value, { withSeconds })
  return <span className={`font-mono text-mono-sm tabular-nums ${className}`}>{text}</span>
}
