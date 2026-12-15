import { api } from './api'

export async function listCompanies(params = {}) {
  const { data } = await api.get('/companies', { params })
  return data
}

export async function getCompany(companyId) {
  const { data } = await api.get(`/companies/${companyId}`)
  return data
}

export async function pauseCompany(companyId) {
  const { data } = await api.post(`/companies/${companyId}/pause`)
  return data
}

export async function reactivateCompany(companyId) {
  const { data } = await api.post(`/companies/${companyId}/reactivate`)
  return data
}

export async function resetCompanyPassword(companyId) {
  const { data } = await api.post(`/companies/${companyId}/reset-password`)
  return data
}
