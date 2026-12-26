import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useLoad } from '../api'

const LINKS = [
  ['/', 'Dashboard'], ['/assistant', 'AI Assistant'], ['/knowledge', 'Knowledge Center'],
  ['/leave', 'My Leave'], ['/executions', 'Agent History'],
]
const HR_LINKS = [['/hr', 'HR Overview'], ['/hr/approvals', 'Leave Approvals']]

export default function Layout({ user, onLogout }) {
  const [open, setOpen] = useState(false)
  const health = useLoad('/health').data
  const [light, setLight] = useState(document.documentElement.dataset.theme === 'light')

  function toggleTheme() {
    const theme = light ? 'dark' : 'light'
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('theme', theme) } catch { /* storage may be blocked */ }
    setLight(!light)
  }

  const link = ([to, label]) => (
    <NavLink key={to} to={to} end onClick={() => setOpen(false)}
      className={({ isActive }) => `block rounded-lg px-3 py-2 text-sm transition ${isActive ? 'bg-raised font-medium text-text' : 'text-muted hover:text-text'}`}>
      {label}
    </NavLink>
  )

  return (
    <div className="min-h-screen md:flex">
      <div className="flex items-center justify-between border-b border-line p-4 md:hidden">
        <strong>WorkMate AI</strong>
        <button className="btn-ghost" aria-expanded={open} onClick={() => setOpen(!open)}>Menu</button>
      </div>
      <aside className={`${open ? 'block' : 'hidden'} border-line bg-surface p-4 md:sticky md:top-0 md:flex md:h-screen md:w-60 md:shrink-0 md:flex-col md:border-r`}>
        <div className="mb-6 hidden px-3 md:block">
          <div className="text-lg font-semibold">WorkMate <span className="text-cyan">AI</span></div>
          <div className="text-xs text-muted">TechNova Solutions (fictional)</div>
        </div>
        <nav className="space-y-1">
          {LINKS.map(link)}
          {user.role === 'hr' && (
            <>
              <p className="px-3 pt-4 text-xs font-medium text-muted">HR</p>
              {HR_LINKS.map(link)}
            </>
          )}
        </nav>
        <div className="mt-6 space-y-2 md:mt-auto">
          <div className="px-3 text-sm">{user.full_name}<div className="text-xs text-muted">{user.department}</div></div>
          <button className="btn-ghost w-full" onClick={toggleTheme}>{light ? 'Dark mode' : 'Light mode'}</button>
          <button className="btn-ghost w-full" onClick={onLogout}>Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-8"><div className="page mx-auto max-w-5xl">
        {health?.ai_mode === 'offline' && <p className="mb-4 rounded-lg border border-warn px-3 py-2 text-xs text-warn">Offline mode: no AI model. Search matches keywords and quotes policy text.</p>}
        {health?.index_ready === false && <p role="alert" className="mb-4 rounded-lg border border-bad px-3 py-2 text-xs text-bad">The search index is out of date. HR: open Knowledge Center and press Re-index.</p>}<Outlet /></div></main>
    </div>
  )
}
