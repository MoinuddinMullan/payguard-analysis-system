import axios from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api',
})

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('payguard_token') || localStorage.getItem('payguard_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const payload = error.response?.data?.error
    if (error.response?.status === 401) {
      sessionStorage.removeItem('payguard_token')
      localStorage.removeItem('payguard_token')
    }
    return Promise.reject({
      code: payload?.code || (error.request ? 'NETWORK_ERROR' : 'INTERNAL_ERROR'),
      message: payload?.message || 'Unable to reach PayGuard.',
      details: payload?.details || [],
      requestId: payload?.request_id,
      status: error.response?.status,
    })
  },
)
