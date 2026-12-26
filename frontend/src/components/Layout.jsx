import React, { useEffect, useState } from 'react'
import { NavLink } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  LayoutDashboard,
  MessageSquare,
  Moon,
  Package,
  Settings,
  ShieldCheck,
  Sun,
} from 'lucide-react'

const PRIMARY_LINKS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/shipments', label: 'Shipments', icon: Package },
  { to: '/conversations', label: 'Conversations', icon: MessageSquare },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
]

const OPS_LINKS = [
  { to: '/monitoring', label: 'Live Monitoring', icon: Activity },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export const MainLayout = ({ children }) => {
  const [light, setLight] = useState(() => {
    try {
      return localStorage.getItem('dellivery-cc-theme') === 'light'
    } catch {
      return false
    }
  })

  useEffect(() => {
    document.documentElement.classList.toggle('light', light)
    try {
      localStorage.setItem('dellivery-cc-theme', light ? 'light' : 'dark')
    } catch {
      // ignore storage errors
    }
  }, [light])

  return (
    <div className="cc-shell">
      <aside className="cc-sidebar">
        <div className="cc-brand">
          <div className="cc-brand-icon">
            <ShieldCheck size={20} strokeWidth={2.4} />
          </div>
          <div>
            <div className="cc-brand-title">Dellivery</div>
            <div className="cc-brand-sub">AI Logistics Command</div>
          </div>
        </div>

        <div className="cc-workspace-pill">
          NDR RESCUE
          <span>LIVE</span>
        </div>

        <nav className="cc-nav" aria-label="Main navigation">
          {PRIMARY_LINKS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => `cc-nav-link${isActive ? ' active' : ''}`}
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}

          <div className="cc-nav-caption">OPERATIONS</div>

          {OPS_LINKS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => `cc-nav-link${isActive ? ' active' : ''}`}
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="cc-sidebar-footer">
          <div className="cc-lang-bar">
            <strong>Multilingual AI</strong>
            English · Hindi · Hinglish · Tamil
          </div>
          <button
            type="button"
            className="cc-btn"
            style={{ width: '100%' }}
            onClick={() => setLight((prev) => !prev)}
          >
            {light ? <Moon size={15} /> : <Sun size={15} />}
            {light ? 'Dark mode' : 'Light mode'}
          </button>
        </div>
      </aside>

      <main className="cc-main">{children}</main>
    </div>
  )
}
