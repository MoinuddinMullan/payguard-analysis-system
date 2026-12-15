import { formatINRCompact, formatNumber } from './format'
import { friendlyReason } from './labels'

export function summarizeOverview(data) {
  const total = data?.kpis?.total_transactions?.value
  const rate = data?.kpis?.success_rate?.value
  const alerts = data?.kpis?.potential_fraud_alerts?.value
  if (!data || total === null || total === undefined || total === 0) {
    return 'No payments found in this period. Try choosing a longer time range.'
  }
  const topReason = data?.failure_reasons?.[0]?.reason
  const reasonNote = topReason ? ` Top problem: ${friendlyReason(topReason).toLowerCase()}.` : ''
  const outOf100 = Math.round(Number(rate) || 0)
  return `Last period: ${outOf100} of every 100 finished payments went through. ${formatNumber(alerts || 0)} need a double-check.${reasonNote}`
}

export function summarizePayments(data) {
  if (!data || !data.total) {
    return 'No matching payments in this view. Clear filters or pick another time range.'
  }
  const c = data.status_counts || {}
  return `Showing ${formatNumber(data.total)} payments: ${formatNumber(c.SUCCESS || 0)} went through, ${formatNumber(c.FAILED || 0)} failed, and ${formatNumber(c.FLAGGED || 0)} are on hold.`
}

export function summarizeFailures(data) {
  const failed = data?.kpis?.total_failed?.value
  const rate = data?.kpis?.failure_rate?.value
  const top = data?.kpis?.top_failure_reason?.reason
  if (!data || !failed) {
    return 'No failed payments recorded in this period.'
  }
  const outOf100 = Math.round(Number(rate) || 0)
  return `${formatNumber(failed)} payments failed (${outOf100} out of 100 finished), mostly from ${friendlyReason(top).toLowerCase()}.`
}

export function summarizeFraud(data) {
  const flagged = data?.kpis?.flagged_transactions?.value
  const high = data?.kpis?.high_risk_transactions?.value
  const pending = data?.kpis?.pending_investigations?.value
  if (!data) {
    return 'Check the list below to see which payments need a look.'
  }
  return `${formatNumber(flagged || 0)} payments need a double-check (${formatNumber(high || 0)} review soon or now); ${formatNumber(pending || 0)} cases are waiting.`
}

export function summarizeInvestigations(openCount) {
  if (!openCount) {
    return 'No cases are waiting for a review right now.'
  }
  return `${formatNumber(openCount)} cases are waiting for a team decision. Pick one from the list to begin.`
}

export function summarizeCustomers(data) {
  const active = data?.kpis?.active_customers?.value
  const unusual = data?.kpis?.unusual_behaviour_customers
  if (!data || !active) {
    return 'No customer activity found for the selected time window.'
  }
  return `${formatNumber(active)} customers made payments; ${formatNumber(unusual || 0)} showed unusual behaviour worth checking.`
}

export function summarizeMerchants(data) {
  const active = data?.kpis?.active_merchants
  const elevated = data?.kpis?.elevated_failure_merchants
  const rate = data?.kpis?.pooled_success_rate
  if (!data || !active) {
    return 'No active merchant activity found in this time range.'
  }
  const outOf100 = Math.round(Number(rate) || 0)
  return `${formatNumber(active)} merchants took payments (${outOf100} of 100 went through); ${formatNumber(elevated || 0)} are failing more than usual.`
}

export function summarizeModels(activeMetric) {
  if (!activeMetric) {
    return 'No fraud detection checks have been run yet. Open Full details to train one.'
  }
  const recallOutOf100 = Math.round((Number(activeMetric.recall) || 0) * 100)
  const precOutOf100 = Math.round((Number(activeMetric.precision) || 0) * 100)
  const qualityNote = recallOutOf100 < 40 || precOutOf100 < 30 ? ' Modest results on demo data.' : ''
  return `It catches ${recallOutOf100} of every 100 fraud cases, and ${precOutOf100} of every 100 alerts are right.${qualityNote} Based on demo data.`
}

export function summarizeMonitoring(running, openAlerts) {
  return running
    ? `Demo payment feed is running with ${formatNumber(openAlerts || 0)} alerts waiting for review.`
    : 'Demo payment feed is paused. Press Start anytime to watch sample payments arrive.'
}

export function summarizeReports(report) {
  if (!report) {
    return 'Pick a report and time range, then download a summary in CSV or PDF.'
  }
  return `Viewing ${report.title || 'report'} covering ${formatINRCompact(report?.payload?.key_findings?.[0]?.value) || 'recorded activity'}.`
}
