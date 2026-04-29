import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
})

/**
 * Upload a file for analysis with upload progress tracking.
 * @param {File} file
 * @param {function} onProgress - (percent: number) => void
 */
export async function analyzeFile(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)

  const response = await api.post('/analyze', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    },
  })
  return response.data
}

export async function fetchHistory(limit = 20, offset = 0) {
  const response = await api.get('/history', { params: { limit, offset } })
  return response.data
}

export async function checkHealth() {
  const response = await api.get('/health')
  return response.data
}

export function formatBytes(bytes) {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`
}

export function formatMs(ms) {
  if (!ms) return '—'
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

export function verdictColor(verdict) {
  return {
    Real:       '#00ff88',
    Fake:       '#ff3355',
    Suspicious: '#ffaa00',
  }[verdict] || '#5a6a85'
}

export function verdictClass(verdict) {
  return {
    Real:       'verdict-real',
    Fake:       'verdict-fake',
    Suspicious: 'verdict-suspicious',
  }[verdict] || ''
}

export function verdictBgClass(verdict) {
  return {
    Real:       'verdict-bg-real',
    Fake:       'verdict-bg-fake',
    Suspicious: 'verdict-bg-suspicious',
  }[verdict] || ''
}
