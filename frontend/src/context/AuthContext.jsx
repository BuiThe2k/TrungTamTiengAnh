import { createContext, useContext, useEffect, useState } from 'react'
import { authApi } from '../api/endpoints'

const AuthContext = createContext(null)

export function defaultRouteForRole(role) {
  if (role === 'TEACHER') return '/teacher/timetable'
  if (role === 'STUDENT') return '/student/timetable'
  return '/dashboard'
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('httt24_user') || 'null')
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('httt24_token')))

  const persistSession = (token, userObj) => {
    localStorage.setItem('httt24_token', token)
    localStorage.setItem('httt24_user', JSON.stringify(userObj))
    setUser(userObj)
  }

  useEffect(() => {
    const token = localStorage.getItem('httt24_token')
    if (!token) {
      setLoading(false)
      return
    }
    authApi
      .me()
      .then((u) => {
        setUser(u)
        localStorage.setItem('httt24_user', JSON.stringify(u))
      })
      .catch(() => {
        localStorage.removeItem('httt24_token')
        localStorage.removeItem('httt24_user')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const login = async (username, password) => {
    const res = await authApi.login({ username, password })
    persistSession(res.access_token, res.user)
    return res.user
  }

  const register = async (payload) => {
    const res = await authApi.register(payload)
    persistSession(res.access_token, res.user)
    return res.user
  }

  const setupAdmin = async (payload) => {
    const res = await authApi.setupAdmin(payload)
    persistSession(res.access_token, res.user)
    return res.user
  }

  const changePassword = async (currentPassword, newPassword) => {
    const res = await authApi.changePassword({ current_password: currentPassword, new_password: newPassword })
    persistSession(res.access_token, res.user)
    return res.user
  }

  const logout = () => {
    if (localStorage.getItem('httt24_token')) {
      authApi.logout().catch(() => { })
    }
    localStorage.removeItem('httt24_token')
    localStorage.removeItem('httt24_user')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, setupAdmin, changePassword, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
