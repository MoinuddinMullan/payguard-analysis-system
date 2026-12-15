import { api } from './api'
import { saveBlobDownload } from '../utils/csv'

export async function listReports(params = {}, signal) {
  const { data } = await api.get('/reports', { params, signal })
  return data
}

export async function generateReport(payload) {
  const { data } = await api.post('/reports', payload)
  return data
}

export async function getReport(reportId, signal) {
  const { data } = await api.get(`/reports/${encodeURIComponent(reportId)}`, { signal })
  return data
}

export async function downloadReport(reportId, format = 'csv') {
  const response = await api.get(`/reports/${encodeURIComponent(reportId)}/download`, {
    params: { format },
    responseType: 'blob',
  })
  saveBlobDownload(response.data, `${reportId}.${format}`)
}

export const reportService = {
  listReports,
  generateReport,
  getReport,
  downloadReport,
}
