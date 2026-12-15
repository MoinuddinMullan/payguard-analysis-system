import { api } from './api'

export async function login(email, password, rememberMe) {
  const { data } = await api.post('/auth/login', { email, password, remember_me: Boolean(rememberMe) })
  const storage = rememberMe ? localStorage : sessionStorage
  const other = rememberMe ? sessionStorage : localStorage
  other.removeItem('payguard_token')
  storage.setItem('payguard_token', data.access_token)
  return data
}

export async function me() {
  const { data } = await api.get('/auth/me')
  return data
}

export async function logout() {
  await api.post('/auth/logout')
  sessionStorage.removeItem('payguard_token')
  localStorage.removeItem('payguard_token')
}

export async function changePassword(currentPassword, newPassword) {
  const { data } = await api.post('/auth/change-password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
  return data
}

export const authService = { login, me, logout, changePassword }
