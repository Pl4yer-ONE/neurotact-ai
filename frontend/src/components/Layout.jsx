import { NavLink, Outlet, useLocation } from 'react-router-dom'

const NAV_ITEMS = [
  { section: 'Overview' },
  { path: '/', label: 'Dashboard', icon: '📊' },
  { path: '/matches', label: 'Match History', icon: '🎮' },
  { section: 'Analysis' },
  { path: '/heatmaps', label: 'Player Heatmaps', icon: '🔥' },
  { path: '/coaching', label: 'AI Coaching', icon: '🧠' },
  { section: 'Deep Intel' },
  { path: '/analysis/latest', label: 'Deep Analysis', icon: '🎯' },
  { path: '/radar/latest', label: 'Radar Replayer', icon: '📡' },
  { section: 'Players' },
  { path: '/players', label: 'Player Search', icon: '🔍' },
]

export default function Layout() {
  const location = useLocation()

  return (
    <div className="app-layout">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="sidebar-logo-icon">N</div>
          <span className="sidebar-logo-text">NeuroTact</span>
        </div>

        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item, i) => {
            if (item.section) {
              return (
                <div key={`section-${i}`} className="sidebar-section-label">
                  {item.section}
                </div>
              )
            }
            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) =>
                  `sidebar-link ${isActive ? 'active' : ''}`
                }
              >
                <span className="sidebar-link-icon">{item.icon}</span>
                {item.label}
              </NavLink>
            )
          })}
        </nav>

        <div className="sidebar-user">
          <div className="sidebar-avatar">👤</div>
          <div className="sidebar-user-info">
            <div className="sidebar-user-name">Player</div>
            <div className="sidebar-user-rank">Connect Steam to sync</div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  )
}
