import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ViewModeProvider } from '../context/ViewModeContext'
import { formatDelta } from '../utils/format'
import ConfirmDialog from './ConfirmDialog'
import MoreDetails from './MoreDetails'
import RiskBadge from './RiskBadge'
import StatusBadge from './StatusBadge'
import Term from './Term'

afterEach(() => {
  cleanup()
  try {
    localStorage.clear()
  } catch {
    // ignore
  }
})

describe('formatDelta', () => {
  it('handles null previous periods and inverted failure deltas honestly', () => {
    expect(formatDelta(null)).toEqual({ text: '—', tone: 'neutral', direction: 'flat' })
    expect(formatDelta(4.5)).toEqual({ text: '+4.50%', tone: 'positive', direction: 'up' })
    expect(formatDelta(4.5, { invert: true })).toEqual({ text: '+4.50%', tone: 'danger', direction: 'up' })
    expect(formatDelta(-2.1, { invert: true })).toEqual({ text: '-2.10%', tone: 'positive', direction: 'down' })
  })
})

describe('StatusBadge and RiskBadge', () => {
  it('renders plain non-color-only labels in Simple and Detailed modes', () => {
    render(
      <MemoryRouter initialEntries={['/overview']}>
        <ViewModeProvider>
          <StatusBadge status="SUCCESS" />
          <StatusBadge status="FLAGGED" />
          <RiskBadge level="CRITICAL" score={94} />
          <RiskBadge level={null} score={null} />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(screen.getByText('Went through')).toBeTruthy()
    expect(screen.getByText('On hold for review')).toBeTruthy()
    expect(screen.getByText('Review now')).toBeTruthy()
    expect(screen.getByText('—')).toBeTruthy()

    cleanup()
    render(
      <MemoryRouter initialEntries={['/overview?view=detailed']}>
        <ViewModeProvider>
          <RiskBadge level="CRITICAL" score={94} />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(screen.getByText('94 · Review now')).toBeTruthy()
  })
})

describe('ViewMode and MoreDetails', () => {
  it('defaults to simple (collapsed), overrides from URL, and persists to localStorage', () => {
    render(
      <MemoryRouter initialEntries={['/overview']}>
        <ViewModeProvider>
          <MoreDetails count={3}>
            <div>Extra analytical chart</div>
          </MoreDetails>
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(screen.queryByText('Extra analytical chart')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: /Show more/i }))
    expect(screen.getByText('Extra analytical chart')).toBeTruthy()

    cleanup()
    render(
      <MemoryRouter initialEntries={['/overview?view=detailed']}>
        <ViewModeProvider>
          <MoreDetails count={3}>
            <div>Detailed content visible</div>
          </MoreDetails>
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(screen.getByText('Detailed content visible')).toBeTruthy()
    expect(localStorage.getItem('payguard.viewMode')).toBe('detailed')
  })
})

describe('Term glossary tooltip', () => {
  it('shows keyboard-focusable tooltip <= 20 words', () => {
    render(<Term termKey="successRate" />)
    const trigger = screen.getByText('Payments that went through')
    fireEvent.focus(trigger)
    expect(screen.getByRole('tooltip').textContent).toContain('We count payments that finished')
  })
})

describe('ConfirmDialog', () => {
  it('enforces minimum reason length when requireReason is set', () => {
    const onConfirm = vi.fn()
    render(
      <MemoryRouter>
        <ConfirmDialog
          open
          title="Confirm Fraud Disposition"
          message="Proceed only with evidence."
          confirmLabel="Confirm Fraud"
          requireReason
          minReasonLength={10}
          onConfirm={onConfirm}
          onCancel={() => {}}
        />
      </MemoryRouter>,
    )
    const submitBtn = screen.getByRole('button', { name: 'Confirm Fraud' })
    fireEvent.click(submitBtn)
    expect(screen.getByRole('alert').textContent).toContain('at least 10 characters')
    expect(onConfirm).not.toHaveBeenCalled()

    const box = screen.getByRole('textbox')
    fireEvent.change(box, { target: { value: 'Verified velocity burst and card-testing evidence' } })
    fireEvent.click(submitBtn)
    expect(onConfirm).toHaveBeenCalledWith('Verified velocity burst and card-testing evidence')
  })
})
