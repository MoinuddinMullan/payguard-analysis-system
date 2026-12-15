export function formatINR(value, decimals = 0) {
  if (value === null || value === undefined || value === '' || !Number.isFinite(Number(value))) return '—'
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number(value))
}

export function formatINRCompact(value) {
  if (value === null || value === undefined || value === '' || !Number.isFinite(Number(value))) return '—'
  const n = Number(value)
  const abs = Math.abs(n)
  const sign = n < 0 ? '-' : ''
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} Cr`
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} L`
  if (abs >= 1e3) return `${sign}₹${(abs / 1e3).toFixed(2)} K`
  return formatINR(n)
}

export function formatNumber(value) {
  if (value === null || value === undefined || value === '' || !Number.isFinite(Number(value))) return '—'
  return new Intl.NumberFormat('en-IN').format(Number(value))
}

export function formatPercent(value, dp = 1) {
  if (value === null || value === undefined || value === '' || !Number.isFinite(Number(value))) return '—'
  return `${Number(value).toFixed(dp)}%`
}

export function formatDelta(pct, { invert = false, suffix = '%' } = {}) {
  if (pct === null || pct === undefined || !Number.isFinite(Number(pct))) {
    return { text: '—', tone: 'neutral', direction: 'flat' }
  }
  const n = Number(pct)
  const sign = n > 0 ? '+' : ''
  const direction = n > 0 ? 'up' : n < 0 ? 'down' : 'flat'
  let tone = 'neutral'
  if (n > 0) tone = invert ? 'danger' : 'positive'
  else if (n < 0) tone = invert ? 'positive' : 'danger'
  return { text: `${sign}${n.toFixed(2)}${suffix}`, tone, direction }
}

export function formatIST(value, { withSeconds = false } = {}) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const datePart = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)
  const timePart = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    ...(withSeconds ? { second: '2-digit' } : {}),
    hour12: false,
  }).format(date)
  return `${datePart}, ${timePart} IST`
}

export function formatISTTimeOnly(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return `${new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)} IST`
}

export function formatRelative(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000)
  if (diffSec < 60) return 'just now'
  const mins = Math.floor(diffSec / 60)
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  const days = Math.floor(hrs / 24)
  if (days < 30) return `${days}d ago`
  return formatIST(value)
}

function getISTDayKey(date) {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(date)
}

export function formatFriendlyDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function formatFriendlyTimeOnly(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  })
    .format(date)
    .toLowerCase()
}

export function formatFriendlyTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const now = new Date()
  const todayKey = getISTDayKey(now)
  const yestKey = getISTDayKey(new Date(now.getTime() - 86400000))
  const targetKey = getISTDayKey(date)
  const timeStr = formatFriendlyTimeOnly(date)
  if (targetKey === todayKey) return `Today, ${timeStr}`
  if (targetKey === yestKey) return `Yesterday, ${timeStr}`
  const dateStr = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: 'numeric',
    month: 'short',
  }).format(date)
  return `${dateStr}, ${timeStr}`
}

export function formatFriendlyRef(rawId, prefixOverride) {
  if (!rawId) return '—'
  const str = String(rawId).trim()
  const upper = str.toUpperCase()
  const suffix = str.includes('-') ? str.split('-').slice(1).join('-') : str
  if (prefixOverride) return `${prefixOverride} #${suffix}`
  if (upper.startsWith('TXN-')) return `Payment #${suffix}`
  if (upper.startsWith('CASE-')) return `Case #${suffix}`
  if (upper.startsWith('CUST-')) return `Customer #${suffix}`
  if (upper.startsWith('MRC-')) return `Merchant #${suffix}`
  if (upper.startsWith('ALT-')) return `Alert #${suffix}`
  if (upper.startsWith('DEV-')) return `Device #${suffix.split('-')[0]}`
  if (upper.startsWith('EXP-')) return `Run #${suffix}`
  if (upper.startsWith('MDL-')) return `Model #${suffix}`
  if (upper.startsWith('RPT-')) return `Report #${suffix}`
  if (upper.startsWith('NTF-')) return `Notice #${suffix}`
  if (upper.startsWith('IMP-')) return `Upload #${suffix}`
  return str
}
