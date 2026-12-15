import { useId, useState } from 'react'
import { GLOSSARY } from '../utils/labels'

export default function Term({ termKey, children, label }) {
  const [open, setOpen] = useState(false)
  const tipId = useId()
  const entry = GLOSSARY[termKey]
  const text = label || children || entry?.label || termKey
  const tooltip = entry?.tooltip

  if (!tooltip) {
    return <span>{text}</span>
  }

  return (
    <span
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <span
        tabIndex={0}
        aria-describedby={open ? tipId : undefined}
        title={tooltip}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        className="border-b border-dotted border-text-secondary/70 cursor-help focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep rounded-sm"
      >
        {text}
      </span>
      {open && (
        <span
          id={tipId}
          role="tooltip"
          className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 z-50 w-60 p-2 rounded bg-primary-deep text-on-primary-deep text-label-sm font-normal leading-snug shadow-lg pointer-events-none"
        >
          {tooltip}
        </span>
      )}
    </span>
  )
}
