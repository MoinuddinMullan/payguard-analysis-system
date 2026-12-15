import { api } from './api'

export async function listCases(params = {}, signal) {
  const { data } = await api.get('/investigations', { params, signal })
  return data
}

export async function createCase(payload) {
  const { data } = await api.post('/investigations', payload)
  return data
}

export async function getCaseDetail(caseId, signal) {
  const { data } = await api.get(`/investigations/${encodeURIComponent(caseId)}`, { signal })
  return data
}

export async function updateCase(caseId, payload) {
  const { data } = await api.patch(`/investigations/${encodeURIComponent(caseId)}`, payload)
  return data
}

export async function addCaseNote(caseId, note) {
  const { data } = await api.post(`/investigations/${encodeURIComponent(caseId)}/notes`, { note })
  return data
}

export const investigationService = {
  listCases,
  createCase,
  getCaseDetail,
  updateCase,
  addCaseNote,
}
