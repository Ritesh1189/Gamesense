import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import api, { tokenStore } from '../services/api'

const AuthContext = createContext(null)
const USER_KEY = 'gs_user'

const LOGIN_FIELD = { student: 'student_id', teacher: 'teacher_id', admin: 'username' }

function readUser() {
  try { return tokenStore.get() ? JSON.parse(sessionStorage.getItem(USER_KEY)) : null } catch { return null }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(readUser)

  const login = useCallback(async (role, identifier, password) => {
    const { data } = await api.post(`/auth/${role}/login`, { [LOGIN_FIELD[role]]: identifier, password })
    tokenStore.set(data.access_token)
    const u = { ...data.user, role: data.role }
    sessionStorage.setItem(USER_KEY, JSON.stringify(u))
    setUser(u)
    return data.redirect
  }, [])

  const logout = useCallback(async () => {
    try { await api.post('/auth/logout') } catch { /* token may already be invalid */ }
    tokenStore.clear()
    sessionStorage.removeItem(USER_KEY)
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, login, logout }), [user, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
