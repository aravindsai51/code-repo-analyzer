import { useState, useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, NavLink, useLocation } from 'react-router-dom'
import ChatPage from './pages/ChatPage'
import DiagramsPage from './pages/DiagramsPage'
import LogsPage from './pages/LogsPage'
import DashboardPage from './pages/DashboardPage'
import { healthApi } from './api'

// Icons as simple SVG components
const Icons = {
    Dashboard: () => (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="nav-item-icon">
            <rect x="3" y="3" width="7" height="7" rx="1" />
            <rect x="14" y="3" width="7" height="7" rx="1" />
            <rect x="3" y="14" width="7" height="7" rx="1" />
            <rect x="14" y="14" width="7" height="7" rx="1" />
        </svg>
    ),
    Chat: () => (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="nav-item-icon">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
    ),
    Diagram: () => (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="nav-item-icon">
            <path d="M12 3v18M3 12h18" />
            <circle cx="12" cy="12" r="3" />
            <circle cx="12" cy="3" r="2" />
            <circle cx="12" cy="21" r="2" />
            <circle cx="3" cy="12" r="2" />
            <circle cx="21" cy="12" r="2" />
        </svg>
    ),
    Logs: () => (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="nav-item-icon">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <path d="M14 2v6h6" />
            <path d="M16 13H8M16 17H8M10 9H8" />
        </svg>
    ),
    Settings: () => (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="nav-item-icon">
            <circle cx="12" cy="12" r="3" />
            <path d="M12 1v4M12 19v4M4.22 4.22l2.83 2.83M16.95 16.95l2.83 2.83M1 12h4M19 12h4M4.22 19.78l2.83-2.83M16.95 7.05l2.83-2.83" />
        </svg>
    ),
}

// Sidebar component
function Sidebar() {
    const location = useLocation()

    const navItems = [
        { path: '/', label: 'Dashboard', icon: Icons.Dashboard },
        { path: '/chat', label: 'Ask Questions', icon: Icons.Chat },
        { path: '/diagrams', label: 'Diagrams', icon: Icons.Diagram },
        { path: '/logs', label: 'Log Analysis', icon: Icons.Logs },
    ]

    return (
        <aside className="sidebar">
            <div className="sidebar-header">
                <div className="sidebar-logo">&lt;/&gt;</div>
                <span className="sidebar-title">Code Analyzer</span>
            </div>

            <nav className="sidebar-nav">
                <div className="nav-section">
                    <div className="nav-section-title">Main</div>
                    {navItems.map(item => (
                        <NavLink
                            key={item.path}
                            to={item.path}
                            className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                        >
                            <item.icon />
                            {item.label}
                        </NavLink>
                    ))}
                </div>
            </nav>

            <div style={{ padding: 'var(--space-md)', borderTop: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Code Repository Analyzer v1.0
                </div>
            </div>
        </aside>
    )
}

// Header component
function Header({ title }) {
    const [status, setStatus] = useState({ status: 'checking' })

    useEffect(() => {
        healthApi.check()
            .then(data => setStatus(data))
            .catch(() => setStatus({ status: 'offline' }))
    }, [])

    return (
        <header className="header">
            <h1 className="header-title">{title}</h1>
            <div className="header-actions">
                <span className={`badge ${status.status === 'ok' ? 'badge-success' : 'badge-error'}`}>
                    {status.status === 'ok' ? '● Connected' : '○ Offline'}
                </span>
                {status.embeddings_count > 0 && (
                    <span className="badge badge-info">
                        {status.embeddings_count} embeddings
                    </span>
                )}
            </div>
        </header>
    )
}

// Page titles
const pageTitles = {
    '/': 'Dashboard',
    '/chat': 'Ask Questions',
    '/diagrams': 'Flow Diagrams',
    '/logs': 'Log Analysis',
}

function AppContent() {
    const location = useLocation()
    const title = pageTitles[location.pathname] || 'Code Repository Analyzer'

    return (
        <>
            <Sidebar />
            <main className="main-content">
                <Header title={title} />
                <div className="page-content">
                    <Routes>
                        <Route path="/" element={<DashboardPage />} />
                        <Route path="/chat" element={<ChatPage />} />
                        <Route path="/diagrams" element={<DiagramsPage />} />
                        <Route path="/logs" element={<LogsPage />} />
                    </Routes>
                </div>
            </main>
        </>
    )
}

function App() {
    return (
        <Router>
            <div className="app">
                <AppContent />
            </div>
        </Router>
    )
}

export default App
