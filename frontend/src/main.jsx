import '@fontsource-variable/inter'
import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import './index.css'
import Approvals from './pages/Approvals'
import Assistant from './pages/Assistant'
import Dashboard from './pages/Dashboard'
import Executions from './pages/Executions'
import HrDashboard from './pages/HrDashboard'
import Knowledge from './pages/Knowledge'
import Leave from './pages/Leave'
import Login from './pages/Login'

try { document.documentElement.dataset.theme = localStorage.getItem('theme') || 'dark' } catch { /* ignore */ }

function readUser() {
  try {
    return sessionStorage.getItem('token') && JSON.parse(sessionStorage.getItem('user'))
  } catch {
    return null
  }
}

function App() {
  const [user, setUser] = useState(readUser)

  function signIn({ token, user }) {
    sessionStorage.setItem('token', token)
    sessionStorage.setItem('user', JSON.stringify(user))
    setUser(user)
  }
  function signOut() {
    sessionStorage.clear()
    setUser(null)
  }

  if (!user)
    return (
      <Routes>
        <Route path="/login" element={<Login onSignIn={signIn} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )

  // Hiding HR pages is only for convenience; the backend enforces the permission.
  const hr = (page) => (user.role === 'hr' ? page : <Navigate to="/" replace />)
  return (
    <Routes>
      <Route element={<Layout user={user} onLogout={signOut} />}>
        <Route path="/" element={<Dashboard user={user} />} />
        <Route path="/assistant" element={<Assistant />} />
        <Route path="/knowledge" element={<Knowledge user={user} />} />
        <Route path="/leave" element={<Leave />} />
        <Route path="/executions" element={<Executions user={user} />} />
        <Route path="/hr" element={hr(<HrDashboard />)} />
        <Route path="/hr/approvals" element={hr(<Approvals />)} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>,
)
