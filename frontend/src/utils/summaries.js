import { formatINRCompact, formatNumber, formatPercent } from './format'
import { friendlyReason } from './labels'

export function summarizeOverview(data) {
  const total = data?.kpis?.total_transactions?.value
  const rate = data?.kpis?.success_rate?.value
  const alerts = data?.kpis?.potential_fraud_alerts?.value
  if (!data || total === null || total === undefined || total === 0) {
    return 'No payments found in this period. Try choosing a longer time range.'
  }
  const topReason = data?.failure_reasons?.[0]?.reason
  const reasonNote = topReason ? ` Top issue: ${friendlyReason(topReason).toLowerCase()}.` : ''
  return `${formatNumber(total)} payments seen, ${formatPercent(rate, 1)} went through, and ${formatNumber(alerts || 0)} need a double-check.${reasonNote}`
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
  return `${formatNumber(failed)} payments failed (${formatPercent(rate, 1)}), mostly from ${friendlyReason(top).toLowerCase()}.`
}

export function summarizeFraud(data) {
  const flagged = data?.kpis?.flagged_transactions?.value
  const high = data?.kpis?.high_risk_transactions?.value
  const pending = data?.kpis?.pending_investigations?.value
  if (!data) {
    return 'Check alerts below to see which payments look unusual.'
  }
  return `${formatNumber(flagged || 0)} payments flagged to double-check (${formatNumber(high || 0)} high risk); ${formatNumber(pending || 0)} cases waiting for a decision.`
}

export function summarizeInvestigations(openCount) {
  if (!openCount) {
    return 'No cases are currently waiting for an analyst decision.'
  }
  return `${formatNumber(openCount)} flagged cases are waiting for human review. Open any row to record a decision.`
}

export function summarizeCustomers(data) {
  const active = data?.kpis?.active_customers?.value
  const unusual = data?.kpis?.unusual_behaviour_customers
  if (!data || !active) {
    return 'No customer activity found for the selected time window.'
  }
  return `${formatNumber(active)} anonymized customers made payments; ${formatNumber(unusual || 0)} showed unusual activity worth checking.`
}

export function summarizeMerchants(data) {
  const active = data?.kpis?.active_merchants
  const elevated = data?.kpis?.elevated_failure_merchants
  const rate = data?.kpis?.pooled_success_rate
  if (!data || !active) {
    return 'No active merchant activity found in this time range.'
  }
  return `${formatNumber(active)} merchants processed payments (${formatPercent(rate, 1)} went through); ${formatNumber(elevated || 0)} are failing more than usual.`
}

export function summarizeModels(activeMetric) {
  if (!activeMetric) {
    return 'No trained fraud models are active yet. Start a training run below.'
  }
  const recallOutOf100 = Math.round((Number(activeMetric.recall) || 0) * 100)
  const precOutOf100 = Math.round((Number(activeMetric.precision) || 0) * 100)
  const qualityTag = recallOutOf100 < 40 || precOutOf100 < 30 ? 'Modest on demo data: ' : ''
  return `${qualityTag}Active model (${activeMetric.model_name}) caught ${recallOutOf100} of every 100 demo fraud cases; ${precOutOf100} in 100 alerts were right.`
}

export function summarizeMonitoring(running, openAlerts) {
  return running
    ? `Simulated payment stream is running with ${formatNumber(openAlerts || 0)} open alerts to review.`
    : 'Simulated payment stream is paused. Resume anytime to test live risk checks.'
}

export function summarizeReports(report) {
  if (!report) {
    return 'Pick a report and time range, then download a summary in CSV or PDF.'
  }
  return `Viewing ${report.title || 'report'} covering ${formatINRCompact(report?.payload?.key_findings?.[0]?.value) || 'recorded activity'}.`
}
