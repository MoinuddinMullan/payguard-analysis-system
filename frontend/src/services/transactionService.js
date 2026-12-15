import { api } from './api'
import { saveBlobDownload } from '../utils/csv'

export async function listTransactions(params = {}, signal) {
  const { data } = await api.get('/transactions', { params, signal })
  return data
}

export async function getTransactionDetail(transactionId, signal) {
  const { data } = await api.get(`/transactions/${encodeURIComponent(transactionId)}`, { signal })
  return data
}

export async function exportTransactionsCsv(params = {}) {
  const response = await api.get('/transactions/export', { params, responseType: 'blob' })
  saveBlobDownload(response.data, 'payguard-transactions.csv')
}

export async function uploadTransactionsCsv(file, { dataSource = 'imported', scoreAfterImport = false } = {}) {
  const form = new FormData()
  form.append('file', file)
  form.append('data_source', dataSource)
  form.append('score_after_import', String(scoreAfterImport))
  const { data } = await api.post('/transactions/upload', form)
  return data
}

export async function listImports(params = {}, signal) {
  const { data } = await api.get('/transactions/imports', { params, signal })
  return data
}

export async function getImportBatch(batchId, signal) {
  const { data } = await api.get(`/transactions/imports/${encodeURIComponent(batchId)}`, { signal })
  return data
}

export async function downloadImportErrorsCsv(batchId) {
  const response = await api.get(`/transactions/imports/${encodeURIComponent(batchId)}/errors.csv`, { responseType: 'blob' })
  saveBlobDownload(response.data, `${batchId}-errors.csv`)
}
