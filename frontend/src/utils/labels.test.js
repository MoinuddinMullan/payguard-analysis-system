import { describe, expect, it } from 'vitest'
import * as constants from './constants'
import { ENUM_LABELS, GLOSSARY } from './labels'
import {
  summarizeCustomers,
  summarizeFailures,
  summarizeFraud,
  summarizeMerchants,
  summarizeModels,
  summarizeOverview,
  summarizePayments,
  summarizeReports,
} from './summaries'

describe('Plain-language labels completeness', () => {
  it('covers every enum value exported in constants.js', () => {
    const groups = [
      ['ROLES', constants.ROLES],
      ['PAYMENT_METHODS', constants.PAYMENT_METHODS],
      ['TRANSACTION_STATUSES', constants.TRANSACTION_STATUSES],
      ['FAILURE_REASONS', constants.FAILURE_REASONS],
      ['MERCHANT_CATEGORIES', constants.MERCHANT_CATEGORIES],
      ['DEVICE_TYPES', constants.DEVICE_TYPES],
      ['DATA_SOURCES', constants.DATA_SOURCES],
      ['LABEL_SOURCES', constants.LABEL_SOURCES],
      ['RISK_LEVELS', constants.RISK_LEVELS],
      ['ALERT_SOURCES', constants.ALERT_SOURCES],
      ['CASE_STATUSES', constants.CASE_STATUSES],
      ['PRIORITIES', constants.PRIORITIES],
      ['DISPOSITIONS', constants.DISPOSITIONS],
      ['NOTIFICATION_CATEGORIES', constants.NOTIFICATION_CATEGORIES],
      ['SEVERITIES', constants.SEVERITIES],
    ]
    for (const [groupName, vals] of groups) {
      const map = ENUM_LABELS[groupName]
      expect(map, `Missing ENUM_LABELS.${groupName}`).toBeTruthy()
      for (const v of vals) {
        expect(map[v], `Missing friendly label for ${groupName}.${v}`).toBeTruthy()
      }
    }
    for (const r of constants.REPORT_TYPES) {
      expect(ENUM_LABELS.REPORT_TYPES[r.value], `Missing report label for ${r.value}`).toBeTruthy()
    }
  })

  it('keeps glossary tooltips concise (<= 20 words)', () => {
    for (const [k, entry] of Object.entries(GLOSSARY)) {
      const wc = entry.tooltip.trim().split(/\s+/).length
      expect(wc, `Tooltip for ${k} too long (${wc} words)`).toBeLessThanOrEqual(20)
    }
  })
})

describe('Summary templates (null-safe and non-causal)', () => {
  it('handles null or empty payloads cleanly', () => {
    expect(summarizeOverview(null)).toContain('No payments found')
    expect(summarizePayments(null)).toContain('No matching payments')
    expect(summarizeFailures(null)).toContain('No failed payments')
    expect(summarizeFraud(null)).toContain('Check alerts')
    expect(summarizeCustomers(null)).toContain('No customer activity')
    expect(summarizeMerchants(null)).toContain('No active merchant activity')
    expect(summarizeModels(null)).toContain('No trained fraud models')
    expect(summarizeReports(null)).toContain('Pick a report')
  })

  it('formats real API fixtures without causal claims', () => {
    const ov = summarizeOverview({
      kpis: {
        total_transactions: { value: 8720 },
        success_rate: { value: 94.7 },
        potential_fraud_alerts: { value: 153 },
      },
      failure_reasons: [{ reason: 'INSUFFICIENT_FUNDS' }],
    })
    expect(ov).toContain('8,720')
    expect(ov).toContain('94.7%')
    expect(ov).toContain('153')
    expect(ov.toLowerCase()).not.toContain('caused by')

    const mSummary = summarizeModels({ model_name: 'XGBoost', recall: 0.42, precision: 0.25 })
    expect(mSummary).toContain('42 of every 100')
    expect(mSummary).toContain('25 in 100')
  })
})
