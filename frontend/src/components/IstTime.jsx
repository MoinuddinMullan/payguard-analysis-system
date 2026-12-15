import { useViewMode } from '../context/ViewModeContext'
import { formatFriendlyTime, formatFriendlyTimeOnly, formatIST, formatISTTimeOnly } from '../utils/format'

export default function IstTime({ value, timeOnly = false, withSeconds = false, className = '' }) {
  const { isDetailed } = useViewMode()
  const fullIst = timeOnly ? formatISTTimeOnly(value) : formatIST(value, { withSeconds })
  const text = isDetailed ? fullIst : timeOnly ? formatFriendlyTimeOnly(value) : formatFriendlyTime(value)
  return (
    <span
      title={isDetailed ? undefined : fullIst}
      className={`${isDetailed ? 'font-mono text-mono-sm' : 'text-body-sm'} tabular-nums ${className}`}
    >
      {text}
    </span>
  )
}
