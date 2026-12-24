import Admin from './pages/Admin'
import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import type { User } from './services/auth'

type Session = { user: User; token: string }

function AppRoutes() {
  const [session, setSession] = useState<Session | null>(null)
  const location = useLocation()

  useEffect(() => {
    if (!session) return
    // FastAPI already verified this token. Use exp only to time the UI sign-out.
    const payload = session.token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { exp } = JSON.parse(atob(payload))
    const timer = window.setTimeout(() => setSession(null), exp * 1000 - Date.now())
    return () => window.clearTimeout(timer)
  }, [session])

  if (session) {
    const admin = session.user.role === "super_admin"
    return (
      <Routes>
        {admin && <Route path="/admin" element={<Admin token={session.token} onLogout={() => setSession(null)} />} />}
        <Route path="/dashboard" element={
          <Dashboard token={session.token} user={session.user} onLogout={() => setSession(null)} />
        } />
        <Route path="*" element={<Navigate to={admin ? "/admin" : "/dashboard"} replace />} />
      </Routes>
    )
  }

  return (
    <Routes>
      <Route path="/register" element={<Login key="register" registering onLogin={setSession} />} />
      <Route path="/login" element={
        <Login key="login" onLogin={setSession}
          notice={location.state?.registered ? 'Account created. Sign in to continue.' : ''} />
      } />
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

export default function App() {
  return <BrowserRouter><AppRoutes /></BrowserRouter>
}
