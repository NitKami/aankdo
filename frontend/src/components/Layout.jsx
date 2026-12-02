import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useSession } from '../App'

const NAV = [
  { to: '/app', label: 'Dashboard', icon: '▦', end: true },
  { to: '/app/ask', label: 'Ask Aankdo', icon: '✦' },
  { to: '/app/scan', label: 'Scan ledger', icon: '◫' },
  { to: '/app/data', label: 'My data', icon: '☰' },
]

export function Logo({ small }) {
  return (
    <span className={`logo ${small ? 'logo-small' : ''}`}>
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <rect width="64" height="64" rx="14" fill="#1F2A44" />
        <path d="M14 46 L26 32 L36 40 L50 20" stroke="#E8A317" strokeWidth="6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="50" cy="20" r="5" fill="#E8A317" />
      </svg>
      <span>Aankdo</span>
    </span>
  )
}

export default function Layout() {
  const { user, signOut, config } = useSession()
  const navigate = useNavigate()
  return (
    <div className="shell">
      <aside className="sidebar">
        <Logo />
        <div className="biz">
          <div className="biz-name">{user.business_name}</div>
          <div className="biz-type">{user.business_type}{user.is_demo && <span className="badge">Demo</span>}</div>
        </div>
        <nav>
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <span className="nav-icon">{n.icon}</span>{n.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          {!config.ai_enabled && <div className="ai-off">AI is off on this server: dashboard only</div>}
          <button className="btn-link" onClick={() => { signOut(); navigate('/') }}>Log out</button>
        </div>
      </aside>
      <main className="main">
        <Outlet />
      </main>
    </div>
  )
}
