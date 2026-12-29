import axios from 'axios'

export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
export const api = axios.create({ baseURL: API_URL })
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('accessToken')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
export const imageUrl = (path) => {
  if (!path || typeof path !== 'string') return ''
  const value = path.trim().replaceAll('\\', '/')
  if (!value) return ''
  if (/^(https?:|data:|blob:)/i.test(value)) return value

  // Product image paths can come from older records without a leading slash.
  const normalizedPath = value.replace(/^\.?\/?(?:backend\/)?/, '').replace(/^\/?/, '/')
  return new URL(normalizedPath, `${API_URL.replace(/\/+$/, '')}/`).toString()
}
export const errorMessage = (error) => error?.response?.data?.detail || error?.response?.data?.thongBao || error.message || 'Đã có lỗi xảy ra.'
