import { useState } from 'react'
import { useViewMode } from '../context/ViewModeContext'
import { formatFriendlyRef } from '../utils/format'
import { ICONS } from '../utils/icons'

export default function CopyRef({ id, prefix, className = '', showCopy = true }) {
  const { isDetailed } = useViewMode()
  const [copied, setCopied] = useState(false)

  if (!id) return <span className="text-text-secondary">—</span>

  const display = isDetailed ? String(id) : formatFriendlyRef(id, prefix)

  async function handleCopy(e) {
    e.stopPropagation()
    try {
      await navigator.clipboard?.writeText(String(id))
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* ignore clipboard unavailability */
    }
  }

  return (
    <span className={`inline-flex items-center gap-1.5 min-w-0 ${className}`}>
      <span className={isDetailed ? 'font-mono text-mono-sm font-medium' : 'font-label text-label-md font-medium'}>
        {display}
      </span>
      {showCopy && (
        <button
          type="button"
          onClick={handleCopy}
          title={copied ? 'Copied!' : `Copy reference ${id}`}
          aria-label={`Copy full reference for ${display}`}
          className="inline-flex items-center justify-center p-1 rounded text-text-secondary hover:text-text-primary hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
        >
          {copied ? <ICONS.checkMark size={13} className="text-on-teal-tint" aria-hidden="true" /> : <ICONS.copy size={13} aria-hidden="true" />}
        </button>
      )}
    </span>
  )
}
