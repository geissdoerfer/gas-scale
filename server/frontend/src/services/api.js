import axios from 'axios'

const API_URL = '/api'

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor to add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor to handle token refresh
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true

      try {
        const refreshToken = localStorage.getItem('refresh_token')
        if (refreshToken) {
          const response = await axios.post(`${API_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          })

          const { access_token } = response.data
          localStorage.setItem('access_token', access_token)

          originalRequest.headers.Authorization = `Bearer ${access_token}`
          return api(originalRequest)
        }
      } catch (refreshError) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('refresh_token')
        localStorage.removeItem('user')
        window.location.href = '/login'
        return Promise.reject(refreshError)
      }
    }

    return Promise.reject(error)
  }
)

export default api

// Auth API
export const authAPI = {
  login: (credentials) => api.post('/auth/login', credentials),
  refresh: (refreshToken) => api.post('/auth/refresh', { refresh_token: refreshToken }),
  getMe: () => api.get('/auth/me'),
  changePassword: (data) => api.post('/auth/change-password', data),
}

// Users API
export const usersAPI = {
  list: () => api.get('/users'),
  create: (userData) => api.post('/users', userData),
  update: (userId, userData) => api.put(`/users/${userId}`, userData),
  delete: (userId) => api.delete(`/users/${userId}`),
}

// Devices API
export const devicesAPI = {
  list: () => api.get('/devices'),
  get: (deviceId) => api.get(`/devices/${deviceId}`),
  create: (deviceData) => api.post('/devices', deviceData),
  bulkImport: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/devices/bulk-import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  delete: (deviceId) => api.delete(`/devices/${deviceId}`),
  calibrate: (deviceId, calibration) => api.patch(`/devices/${deviceId}/calibration`, calibration),
  previewCalibration: (reference) => api.post('/devices/calibration-preview', reference),
  setCylinder: (deviceId, cylinderType, tareKg) =>
    api.patch(`/devices/${deviceId}/cylinder`, { cylinder_type: cylinderType, tare_kg: tareKg }),
  assign: (deviceId, userId) => api.post(`/devices/${deviceId}/assign`, { user_id: userId }),
  unassign: (deviceId, userId) => api.delete(`/devices/${deviceId}/unassign/${userId}`),
  getLatest: (deviceId) => api.get(`/devices/${deviceId}/latest`),
  getReadings: (deviceId, params) => api.get(`/devices/${deviceId}/readings`, { params }),
  getFillLevelHistory: (deviceId, params) => api.get(`/devices/${deviceId}/fill-level-history`, { params }),
}

// Dashboard API
export const dashboardAPI = {
  get: () => api.get('/dashboard'),
}
