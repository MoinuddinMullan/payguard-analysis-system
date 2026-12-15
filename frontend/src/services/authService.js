import { api } from './api'

export async function login(email, password, rememberMe) {
  const { data } = await api.post('/auth/login', { username: email, password, remember_me: Boolean(rememberMe) })
  const storage = rememberMe ? localStorage : sessionStorage
  const other = rememberMe ? sessionStorage : localStorage
  other.removeItem('payguard_token')
  storage.setItem('payguard_token', data.access_token)
  return data
}

export async function register(companyName, password, confirmPassword) {
  const { data } = await api.post('/auth/register', {
    company_name: companyName,
    password,
    confirm_password: confirmPassword,
  })
  sessionStorage.setItem('payguard_token', data.access_token)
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

export const authService = { login, register, me, logout, changePassword }
