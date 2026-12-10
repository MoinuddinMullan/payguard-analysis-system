import { describe, expect, it } from 'vitest'
import { formatINR, formatINRCompact, formatPercent, formatIST } from './format'

describe('PayGuard formatting', () => {
  it('formats INR and null values honestly', () => {
    expect(formatINR(118400)).toBe('₹1,18,400')
    expect(formatINR(null)).toBe('—')
  })
  it('formats compact INR and percentages', () => {
    expect(formatINRCompact(48620000)).toBe('₹4.86 Cr')
    expect(formatPercent(94.24, 2)).toBe('94.24%')
  })
  it('formats IST and rejects invalid dates', () => {
    expect(formatIST('2026-12-09T08:58:00Z')).toContain('IST')
    expect(formatIST('not-a-date')).toBe('—')
  })
})
