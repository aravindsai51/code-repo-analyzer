import { useState, useEffect } from 'react'
import { analysisApi } from '../api'

function DashboardPage() {
    const [status, setStatus] = useState(null)
    const [summary, setSummary] = useState(null)
    const [loading, setLoading] = useState(true)
    const [analyzing, setAnalyzing] = useState(false)
    const [error, setError] = useState(null)

    useEffect(() => {
        loadData()
    }, [])

    async function loadData() {
        setLoading(true)
        setError(null)

        try {
            const statusData = await analysisApi.getStatus()
            setStatus(statusData)

            if (statusData.status === 'complete') {
                const summaryData = await analysisApi.getSummary()
                setSummary(summaryData)
            }
        } catch (err) {
            console.error('Failed to load data:', err)
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    async function startAnalysis(forceReclone = false) {
        setAnalyzing(true)
        setError(null)

        try {
            await analysisApi.analyze(forceReclone, false)

            // Poll for status updates
            const pollInterval = setInterval(async () => {
                try {
                    const statusData = await analysisApi.getStatus()
                    setStatus(statusData)

                    if (statusData.status === 'complete' || statusData.status === 'error') {
                        clearInterval(pollInterval)
                        setAnalyzing(false)

                        if (statusData.status === 'complete') {
                            const summaryData = await analysisApi.getSummary()
                            setSummary(summaryData)
                        }
                    }
                } catch (err) {
                    console.error('Polling error:', err)
                }
            }, 2000)
        } catch (err) {
            setError(err.message)
            setAnalyzing(false)
        }
    }

    if (loading) {
        return (
            <div className="empty-state">
                <div className="spinner" style={{ margin: '0 auto' }}></div>
                <p style={{ marginTop: 'var(--space-md)' }}>Loading...</p>
            </div>
        )
    }

    return (
        <div>
            {error && (
                <div className="card" style={{ background: 'rgba(239, 68, 68, 0.1)', borderColor: 'var(--accent-error)', marginBottom: 'var(--space-lg)' }}>
                    <p style={{ color: 'var(--accent-error)' }}>⚠️ {error}</p>
                </div>
            )}

            {/* Status Card */}
            <div className="card" style={{ marginBottom: 'var(--space-lg)' }}>
                <div className="card-header">
                    <h2 className="card-title">Repository Analysis Status</h2>
                    <div style={{ display: 'flex', gap: 'var(--space-sm)' }}>
                        <button
                            className="btn btn-primary"
                            onClick={() => startAnalysis(false)}
                            disabled={analyzing}
                        >
                            {analyzing ? (
                                <>
                                    <span className="spinner"></span>
                                    Analyzing...
                                </>
                            ) : (
                                'Analyze Repository'
                            )}
                        </button>
                        <button
                            className="btn btn-secondary"
                            onClick={() => startAnalysis(true)}
                            disabled={analyzing}
                        >
                            Force Re-clone
                        </button>
                    </div>
                </div>

                {status && (
                    <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-md)', marginBottom: 'var(--space-md)' }}>
                            <span className={`badge ${status.status === 'complete' ? 'badge-success' :
                                    status.status === 'error' ? 'badge-error' :
                                        status.status === 'not_started' ? 'badge-warning' :
                                            'badge-info'
                                }`}>
                                {status.status.toUpperCase()}
                            </span>
                            <span style={{ color: 'var(--text-secondary)' }}>{status.message}</span>
                        </div>

                        {status.progress > 0 && status.progress < 100 && (
                            <div className="progress-bar" style={{ marginBottom: 'var(--space-md)' }}>
                                <div className="progress-fill" style={{ width: `${status.progress}%` }}></div>
                            </div>
                        )}
                    </div>
                )}
            </div>

            {/* Stats Grid */}
            {status?.status === 'complete' && (
                <div className="grid grid-4" style={{ marginBottom: 'var(--space-lg)' }}>
                    <div className="card stat-card">
                        <div className="stat-icon purple">📦</div>
                        <div className="stat-content">
                            <h3>{status.classes_parsed || 0}</h3>
                            <p>Classes Parsed</p>
                        </div>
                    </div>

                    <div className="card stat-card">
                        <div className="stat-icon green">🗄️</div>
                        <div className="stat-content">
                            <h3>{status.entities_found || 0}</h3>
                            <p>Entities Found</p>
                        </div>
                    </div>

                    <div className="card stat-card">
                        <div className="stat-icon orange">⚙️</div>
                        <div className="stat-content">
                            <h3>{status.services_found || 0}</h3>
                            <p>Services Found</p>
                        </div>
                    </div>

                    <div className="card stat-card">
                        <div className="stat-icon blue">🔗</div>
                        <div className="stat-content">
                            <h3>{status.tables_found || 0}</h3>
                            <p>Tables Detected</p>
                        </div>
                    </div>
                </div>
            )}

            {/* Summary Details */}
            {summary && (
                <div className="grid grid-2">
                    <div className="card">
                        <div className="card-header">
                            <h3 className="card-title">Repository Info</h3>
                        </div>
                        <div style={{ fontSize: '0.875rem' }}>
                            <div style={{ marginBottom: 'var(--space-sm)' }}>
                                <span style={{ color: 'var(--text-muted)' }}>Clone URL:</span>
                                <br />
                                <code style={{ wordBreak: 'break-all' }}>{summary.clone_url}</code>
                            </div>
                            <div>
                                <span style={{ color: 'var(--text-muted)' }}>Branch:</span>
                                <br />
                                <code>{summary.branch}</code>
                            </div>
                        </div>
                    </div>

                    <div className="card">
                        <div className="card-header">
                            <h3 className="card-title">Component Breakdown</h3>
                        </div>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-sm)' }}>
                            <span className="badge badge-success">
                                {summary.entities?.length || 0} Entities
                            </span>
                            <span className="badge badge-info">
                                {summary.services?.length || 0} Services
                            </span>
                            <span className="badge badge-warning">
                                {summary.repositories?.length || 0} Repositories
                            </span>
                            <span className="badge" style={{ background: 'rgba(118, 75, 162, 0.2)', color: '#a78bfa' }}>
                                {summary.controllers?.length || 0} Controllers
                            </span>
                        </div>
                    </div>
                </div>
            )}

            {/* Empty State */}
            {status?.status === 'not_started' && (
                <div className="empty-state">
                    <div className="empty-state-icon">🚀</div>
                    <h3>No Repository Analyzed Yet</h3>
                    <p>
                        Click "Analyze Repository" to clone and analyze your Java codebase.
                        Make sure you've configured your GitLab repository in the config file.
                    </p>
                </div>
            )}
        </div>
    )
}

export default DashboardPage
