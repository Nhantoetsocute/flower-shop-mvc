import { createContext, useContext, useEffect, useState } from 'react'
import { api } from '../services/api'
const AuthContext = createContext(null)
export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => { try { return JSON.parse(localStorage.getItem('nguoiDung')) } catch { return null } })
  useEffect(() => { if (localStorage.getItem('accessToken')) api.get('/api/auth/thong-tin-cua-toi').then(({ data }) => { localStorage.setItem('nguoiDung', JSON.stringify(data)); setUser(data) }).catch(() => {}) }, [])
  const signIn = async (credentials) => {
    const { data } = await api.post('/api/auth/dang-nhap', credentials)
    localStorage.setItem('accessToken', data.accessToken); localStorage.setItem('nguoiDung', JSON.stringify(data.nguoiDung)); setUser(data.nguoiDung)
    return data.nguoiDung
  }
  const signOut = () => { localStorage.removeItem('accessToken'); localStorage.removeItem('nguoiDung'); setUser(null) }
  const capNhatThongTinUser = (updatedFields) => {
    if (!user) return
    const updatedUser = { ...user, ...updatedFields }
    localStorage.setItem('nguoiDung', JSON.stringify(updatedUser))
    setUser(updatedUser)
  }
  return <AuthContext.Provider value={{ user, signIn, signOut, capNhatThongTinUser }}>{children}</AuthContext.Provider>
}
export const useAuth = () => useContext(AuthContext)
