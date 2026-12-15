import { api } from './api'
import { saveBlobDownload } from '../utils/csv'

export async function listModels(signal) {
  const { data } = await api.get('/models', { signal })
  return data
}

export async function getActiveModels(signal) {
  const { data } = await api.get('/models/active', { signal })
  return data
}

export async function listDatasets(signal) {
  const { data } = await api.get('/models/datasets', { signal })
  return data
}

export async function trainModels(payload) {
  const { data } = await api.post('/models/train', payload)
  return data
}

export async function getExperiment(experimentId, signal) {
  const { data } = await api.get(`/models/experiments/${encodeURIComponent(experimentId)}`, { signal })
  return data
}

export async function compareModels(params = {}, signal) {
  const { data } = await api.get('/models/compare', { params, signal })
  return data
}

export async function downloadComparisonCsv(params = {}) {
  const response = await api.get('/models/compare', { params: { ...params, format: 'csv' }, responseType: 'blob' })
  saveBlobDownload(response.data, 'payguard-model-comparison.csv')
}

export async function deployModel(modelId, note = '') {
  const { data } = await api.post(`/models/${encodeURIComponent(modelId)}/deploy`, { note })
  return data
}

export const modelService = {
  listModels,
  getActiveModels,
  listDatasets,
  trainModels,
  getExperiment,
  compareModels,
  downloadComparisonCsv,
  deployModel,
}
