import { api } from './api'
import { saveBlobDownload } from '../utils/csv'

export async function getFraudAnalytics(params = {}, signal) {
  const { data } = await api.get('/analytics/fraud', { params, signal })
  return data
}

export async function listAlerts(params = {}, signal) {
  const { data } = await api.get('/fraud/alerts', { params, signal })
  return data
}

export async function getAlertDetail(alertId, signal) {
  const { data } = await api.get(`/fraud/alerts/${encodeURIComponent(alertId)}`, { signal })
  return data
}

export async function predictFraud(payload) {
  const { data } = await api.post('/fraud/predict', payload)
  return data
}

export async function exportAlertsCsv(params = {}) {
  const response = await api.get('/fraud/alerts/export', { params, responseType: 'blob' })
  saveBlobDownload(response.data, 'payguard-fraud-alerts.csv')
}

export const fraudService = {
  getFraudAnalytics,
  listAlerts,
  getAlertDetail,
  predictFraud,
  exportAlertsCsv,
}
