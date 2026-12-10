import { api } from './api'

export async function login(email, password, rememberMe) {
  const { data } = await api.post('/auth/login', { email, password, remember_me: rememberMe })
  const storage = rememberMe ? localStorage : sessionStorage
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
