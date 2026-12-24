import axios from 'axios'

const TOKEN_KEY = 'gs_token'

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
}

const api = axios.create({ baseURL: '/api' })

api.interceptors.request.use((cfg) => {
  const t = tokenStore.get()
  if (t) cfg.headers.Authorization = `Bearer ${t}`
  return cfg
})

// An expired or revoked login should send the person back to the login page, not leave a dead screen.
// (Failed *login attempts* are also 401s; those stay on the page so the error can be shown.)
api.interceptors.response.use((r) => r, (err) => {
  const url = err?.config?.url ?? ''
  if (err?.response?.status === 401 && tokenStore.get() && !url.includes('/login') && !url.includes('/auth/logout')) {
    tokenStore.clear()
    sessionStorage.removeItem('gs_user')
    if (window.location.pathname !== '/login') window.location.assign('/login')
  }
  return Promise.reject(err)
})

/** Turn an axios error into a message safe to show the user. */
export function errorMessage(err) {
  const d = err?.response?.data
  if (d?.errors) return Object.entries(d.errors).map(([k, v]) => `${k}: ${v}`).join('; ')
  if (d?.error) return d.error
  if (err?.response?.status === 429) return 'Too many attempts. Please wait a minute and try again.'
  return 'Cannot reach the server. Please try again.'
}

/** Per-field messages from a 400 validation response: { field: "message" } (empty if none). */
export function fieldErrors(err) {
  const e = err?.response?.data?.errors
  return e && typeof e === 'object' ? e : {}
}

export default api
