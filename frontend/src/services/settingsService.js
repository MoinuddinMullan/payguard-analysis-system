import { api } from './api'

export async function getSettings(signal) {
  const { data } = await api.get('/settings', { signal })
  return data
}

export async function updateSettings(payload) {
  const { data } = await api.patch('/settings', payload)
  return data
}

export async function rotateApiKey() {
  const { data } = await api.post('/settings/api-key/rotate')
  return data
}

export async function listAuditLogs(params = {}, signal) {
  const { data } = await api.get('/audit-logs', { params, signal })
  return data
}

export const settingsService = {
  getSettings,
  updateSettings,
  rotateApiKey,
  listAuditLogs,
}
