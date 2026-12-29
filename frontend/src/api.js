import axios from 'axios'
import { useCallback, useEffect, useState } from 'react'

// Local dev and Docker use the relative '/api' (Vite/nginx proxy). For a split
// deploy (e.g. Vercel frontend + Render backend) set VITE_API_BASE at build time
// to the backend API address, e.g. https://your-backend.example.com/api
const API_BASE = (import.meta.env.VITE_API_BASE || '/api').replace(/\/+$/, '') || '/api'

export const api = axios.create({ baseURL: API_BASE })

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401 && sessionStorage.getItem('token')) {
    sessionStorage.removeItem('token')
    window.location.assign('/login')
  }
  return Promise.reject(error)
})

export function message(error) {
  const detail = error.response?.data?.detail
  if (Array.isArray(detail)) return detail.map((d) => d.msg.replace('Value error, ', '')).join('. ')
  return detail || 'Cannot reach the server. Is the backend running?'
}

export function useLoad(url) {
  const [state, setState] = useState({ data: null, error: null })
  const reload = useCallback(
    () => api.get(url)
      .then((r) => setState({ data: r.data, error: null }))
      .catch((e) => setState({ data: null, error: message(e) })),
    [url],
  )
  useEffect(() => { setState({ data: null, error: null }); reload() }, [reload])
  return { ...state, reload }
}

// Reads the server's event stream. axios cannot do this in a browser, so this uses fetch.
export async function streamChat(body, onEvent) {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${sessionStorage.getItem('token')}` },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    if (response.status === 401) { sessionStorage.removeItem('token'); window.location.assign('/login') }
    throw { response: { data: await response.json().catch(() => ({})) } }
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finished = false
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const events = buffer.split('\n\n')
    buffer = events.pop()
    for (const event of events) {
      const data = JSON.parse(event.slice(6))
      finished ||= 'reply' in data
      onEvent(data)
    }
  }
  if (!finished) throw { response: { data: { detail: 'The reply was interrupted. Please try again.' } } }
}
