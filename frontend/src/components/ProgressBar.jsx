export default function ProgressBar({ value = 0, label, stepText }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0))
  return (
    <div className="flex flex-col gap-1.5">
      {(label || stepText) && (
        <div className="flex items-center justify-between text-label-md font-label text-text-secondary">
          <span>{stepText || label}</span>
          <span className="tabular-nums text-text-primary">{pct}%</span>
        </div>
      )}
      <div
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        className="w-full h-2.5 rounded-full bg-surface border border-border-subtle overflow-hidden"
      >
        <div
          className="h-full bg-primary-deep transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
