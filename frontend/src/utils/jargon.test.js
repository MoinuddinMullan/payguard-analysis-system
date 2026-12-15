import { describe, expect, it } from 'vitest'
import { formatFriendlyRef, formatFriendlyTime } from './format'
import { PAGE_HELP } from './helpContent'
import { findJargonHits } from './jargon'
import { friendlyAnomalyBand, GLOSSARY, plainTextCleanup } from './labels'
import {
  summarizeCustomers,
  summarizeFailures,
  summarizeFraud,
  summarizeInvestigations,
  summarizeMerchants,
  summarizeModels,
  summarizeMonitoring,
  summarizeOverview,
  summarizePayments,
  summarizeReports,
} from './summaries'

describe('Pass 2 plain-language helpers and jargon lint', () => {
  it('formats friendly references and unusual-behaviour bands cleanly', () => {
    expect(formatFriendlyRef('TXN-993000')).toBe('Payment #993000')
    expect(formatFriendlyRef('CASE-4095')).toBe('Case #4095')
    expect(formatFriendlyRef('CUST-2040')).toBe('Customer #2040')
    expect(formatFriendlyRef('DEV-4E30-KA')).toBe('Device #4E30')
    expect(friendlyAnomalyBand(0.85)).toBe('High')
    expect(friendlyAnomalyBand(0.5)).toBe('Medium')
    expect(friendlyAnomalyBand(0.2)).toBe('Low')
    expect(formatFriendlyTime(new Date().toISOString())).toMatch(/^Today, /)
  })

  it('cleans backend notification and insight strings for Simple view', () => {
    const cleanedAlert = plainTextCleanup('CRITICAL fraud alert on TXN-992992')
    expect(cleanedAlert).toBe('Urgent check needed for Payment #992992')
    expect(findJargonHits(cleanedAlert)).toEqual([])

    const cleanedInsight = plainTextCleanup(
      'On 2026-12-07 (IST), the failure rate reached 7.53% (21/279 txns), exceeding the mean + 2σ threshold of 7.04%.',
    )
    expect(cleanedInsight).not.toContain('IST')
    expect(cleanedInsight).not.toContain('threshold')
    expect(findJargonHits(cleanedInsight)).toEqual([])
  })

  it('produces zero banned jargon hits across all summary templates and glossary tooltips', () => {
    const texts = [
      summarizeOverview({
        kpis: { total_transactions: { value: 500 }, success_rate: { value: 94.7 }, potential_fraud_alerts: { value: 12 } },
        failure_reasons: [{ reason: 'INSUFFICIENT_FUNDS' }],
      }),
      summarizePayments({ total: 100, status_counts: { SUCCESS: 90, FAILED: 5, FLAGGED: 5 } }),
      summarizeFailures({ kpis: { total_failed: { value: 10 }, failure_rate: { value: 5.2 }, top_failure_reason: { reason: 'TIMEOUT' } } }),
      summarizeFraud({ kpis: { flagged_transactions: { value: 8 }, high_risk_transactions: { value: 3 }, pending_investigations: { value: 2 } } }),
      summarizeInvestigations(4),
      summarizeCustomers({ kpis: { active_customers: { value: 200 }, unusual_behaviour_customers: 5 } }),
      summarizeMerchants({ kpis: { active_merchants: 20, elevated_failure_merchants: 2, pooled_success_rate: 95.1 } }),
      summarizeModels({ model_name: 'Random Forest', recall: 0.42, precision: 0.25 }),
      summarizeMonitoring(false, 0),
      summarizeReports(null),
      ...Object.values(GLOSSARY).map((g) => g.label),
      ...Object.values(GLOSSARY).map((g) => g.tooltip),
      ...Object.values(PAGE_HELP).flatMap((h) => [
        h.whatFor,
        ...(h.whatCanDo || []),
        ...(h.terms || []).flatMap((t) => [t.label, t.meaning]),
      ]),
    ]
    for (const t of texts) {
      expect(findJargonHits(t), `Jargon found in: ${t}`).toEqual([])
    }
  })
})
