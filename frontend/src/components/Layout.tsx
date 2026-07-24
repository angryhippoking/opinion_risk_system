import { NavLink, Outlet } from 'react-router-dom'

const NAV_ITEMS = [
  { path: '/', label: '仪表盘', icon: '📊' },
  { path: '/opinions', label: '舆情监测', icon: '📰' },
  { path: '/alerts', label: '预警中心', icon: '🔔' },
  { path: '/reports', label: '报告查看', icon: '📋' },
  { path: '/sources', label: '信息源管理', icon: '🌐' },
]

export default function Layout() {
  return (
    <div className="app-layout">
      {/* 侧边栏 */}
      <aside className="sidebar">
        <div className="sidebar__brand">
          <div className="sidebar__logo">🛡️</div>
          <div className="sidebar__title">
            舆情风险
            <span className="sidebar__subtitle">监测与协同处置平台</span>
          </div>
        </div>

        <nav className="sidebar__nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'nav-item--active' : ''}`
              }
            >
              <span className="nav-item__icon">{item.icon}</span>
              <span className="nav-item__label">{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar__footer">
          <div className="sidebar__version">v1.0.0</div>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  )
}
