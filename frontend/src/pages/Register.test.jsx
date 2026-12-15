import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { register } = vi.hoisted(() => ({ register: vi.fn() }))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ register }),
}))

import Register from './Register'

function renderRegister() {
  return render(
    <MemoryRouter>
      <Register />
    </MemoryRouter>,
  )
}

afterEach(cleanup)

beforeEach(() => {
  register.mockReset()
})

describe('company registration validation', () => {
  it('explains locally when the password contains the company name', () => {
    renderRegister()
    fireEvent.change(screen.getByLabelText('Company name'), { target: { value: 'Example Shop' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Example Shop!2026' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'Example Shop!2026' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))

    expect(screen.getByRole('alert').textContent).toBe(
      'Choose a password that does not contain your company name.',
    )
    expect(register).not.toHaveBeenCalled()
  })

  it('shows backend validation details instead of the generic request error', async () => {
    register.mockRejectedValue({
      message: 'Request validation failed',
      details: [{ message: 'Value error, That company name is reserved.' }],
    })
    renderRegister()
    fireEvent.change(screen.getByLabelText('Company name'), { target: { value: 'Reserved Shop' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'StrongPass!2026' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'StrongPass!2026' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))

    expect((await screen.findByRole('alert')).textContent).toBe('That company name is reserved.')
  })
})
