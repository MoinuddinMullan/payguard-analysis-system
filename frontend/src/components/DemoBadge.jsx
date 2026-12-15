export default function DemoBadge({ containsSimulated = true, compact = false }) {
  if (!containsSimulated) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white/10 text-on-sidebar font-label text-label-sm">
        <span className="w-2 h-2 rounded-full bg-primary shrink-0" />
        <span>INR</span>
      </span>
    )
  }
  return (
    <div className="flex flex-col gap-1">
      <span
        title="Demo data only — not connected to a real bank or payment service"
        className={`inline-flex items-center gap-1.5 rounded font-label text-label-sm ${
          compact
            ? 'px-2.5 py-1 bg-warning-tint text-on-warning-tint border border-warning'
            : 'px-2.5 py-1.5 bg-white/10 text-on-sidebar'
        }`}
      >
        <span className="w-2 h-2 rounded-full bg-primary shrink-0" />
        <span>Demo data · ₹ INR</span>
      </span>
      {!compact && (
        <span data-testid="footer-tz-note" className="px-1 text-[11px] text-on-sidebar/80">
          Times shown in IST
        </span>
      )}
    </div>
  )
}
