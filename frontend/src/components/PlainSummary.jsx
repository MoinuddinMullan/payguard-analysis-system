export default function PlainSummary({ text, note, children }) {
  if (!text && !children) return null
  return (
    <section
      aria-label="Plain summary"
      data-testid="plain-summary"
      className="bg-teal-tint/35 border border-primary/30 rounded-md px-4 py-3 flex flex-wrap items-center justify-between gap-3"
    >
      <div className="min-w-0 flex-1">
        <p className="text-body-md text-text-primary font-medium">{text}</p>
        {note && <p className="text-label-sm font-label text-text-secondary mt-0.5">{note}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2 shrink-0">{children}</div>}
    </section>
  )
}
