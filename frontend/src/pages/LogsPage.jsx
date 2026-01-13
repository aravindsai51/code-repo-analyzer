import { useState } from 'react'
import { logsApi } from '../api'
import ReactMarkdown from 'react-markdown'

function LogsPage() {
    const [activeTab, setActiveTab] = useState('paste')
    const [logContent, setLogContent] = useState('')
    const [analysis, setAnalysis] = useState(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(null)

    // Remote log form state
    const [remoteConfig, setRemoteConfig] = useState({
        host: '',
        port: 22,
        username: '',
        password: '',
        logFilePath: '',
        timestamp: '',
        errorPattern: '',
        contextLines: 50
    })

    async function handleAnalyze() {
        if (!logContent.trim()) {
            setError('Please paste some log content')
            return
        }

        setLoading(true)
        setError(null)
        setAnalysis(null)

        try {
            const result = await logsApi.analyze(logContent)
            setAnalysis(result)
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    async function handleRemoteAnalyze() {
        if (!remoteConfig.host || !remoteConfig.username || !remoteConfig.logFilePath) {
            setError('Please fill in required fields: Host, Username, and Log File Path')
            return
        }

        setLoading(true)
        setError(null)
        setAnalysis(null)

        try {
            const result = await logsApi.analyzeRemote(
                remoteConfig.host,
                remoteConfig.port,
                remoteConfig.username,
                remoteConfig.password,
                remoteConfig.logFilePath,
                remoteConfig.timestamp || null,
                remoteConfig.errorPattern || null,
                remoteConfig.contextLines
            )
            setAnalysis(result)
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    function updateRemoteConfig(key, value) {
        setRemoteConfig(prev => ({ ...prev, [key]: value }))
    }

    return (
        <div>
            <div className="tabs">
                <button
                    className={`tab ${activeTab === 'paste' ? 'active' : ''}`}
                    onClick={() => setActiveTab('paste')}
                >
                    Paste Logs
                </button>
                <button
                    className={`tab ${activeTab === 'remote' ? 'active' : ''}`}
                    onClick={() => setActiveTab('remote')}
                >
                    Remote Server
                </button>
            </div>

            {/* Paste Logs Tab */}
            {activeTab === 'paste' && (
                <div className="card">
                    <div className="card-header">
                        <h3 className="card-title">Paste Error Logs</h3>
                        <button
                            className="btn btn-primary"
                            onClick={handleAnalyze}
                            disabled={loading || !logContent.trim()}
                        >
                            {loading ? (
                                <>
                                    <span className="spinner"></span>
                                    Analyzing...
                                </>
                            ) : (
                                'Analyze Logs'
                            )}
                        </button>
                    </div>

                    <textarea
                        value={logContent}
                        onChange={(e) => setLogContent(e.target.value)}
                        placeholder="Paste your error logs here...

Example:
2024-01-01 12:00:00 ERROR com.example.UserService - Failed to process request
java.lang.NullPointerException: Cannot invoke method on null object
    at com.example.UserService.getUser(UserService.java:45)
    at com.example.UserController.handleRequest(UserController.java:23)
..."
                        style={{ minHeight: '200px', fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}
                    />
                </div>
            )}

            {/* Remote Server Tab */}
            {activeTab === 'remote' && (
                <div className="card">
                    <div className="card-header">
                        <h3 className="card-title">Connect to Remote Server</h3>
                        <button
                            className="btn btn-primary"
                            onClick={handleRemoteAnalyze}
                            disabled={loading}
                        >
                            {loading ? (
                                <>
                                    <span className="spinner"></span>
                                    Connecting...
                                </>
                            ) : (
                                'Fetch & Analyze'
                            )}
                        </button>
                    </div>

                    <div className="grid grid-2" style={{ gap: 'var(--space-md)' }}>
                        <div>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Host *
                            </label>
                            <input
                                type="text"
                                value={remoteConfig.host}
                                onChange={(e) => updateRemoteConfig('host', e.target.value)}
                                placeholder="192.168.1.100 or server.example.com"
                            />
                        </div>

                        <div>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Port
                            </label>
                            <input
                                type="number"
                                value={remoteConfig.port}
                                onChange={(e) => updateRemoteConfig('port', parseInt(e.target.value) || 22)}
                                placeholder="22"
                            />
                        </div>

                        <div>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Username *
                            </label>
                            <input
                                type="text"
                                value={remoteConfig.username}
                                onChange={(e) => updateRemoteConfig('username', e.target.value)}
                                placeholder="ubuntu"
                            />
                        </div>

                        <div>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Password *
                            </label>
                            <input
                                type="password"
                                value={remoteConfig.password}
                                onChange={(e) => updateRemoteConfig('password', e.target.value)}
                                placeholder="••••••••"
                            />
                        </div>
                    </div>

                    <div style={{ marginTop: 'var(--space-md)' }}>
                        <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                            Log File Path *
                        </label>
                        <input
                            type="text"
                            value={remoteConfig.logFilePath}
                            onChange={(e) => updateRemoteConfig('logFilePath', e.target.value)}
                            placeholder="/var/log/myapp/application.log"
                        />
                    </div>

                    <div className="grid grid-2" style={{ gap: 'var(--space-md)', marginTop: 'var(--space-md)' }}>
                        <div>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Timestamp (optional)
                            </label>
                            <input
                                type="text"
                                value={remoteConfig.timestamp}
                                onChange={(e) => updateRemoteConfig('timestamp', e.target.value)}
                                placeholder="2024-01-01 12:00:00"
                            />
                        </div>

                        <div>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Error Pattern (optional)
                            </label>
                            <input
                                type="text"
                                value={remoteConfig.errorPattern}
                                onChange={(e) => updateRemoteConfig('errorPattern', e.target.value)}
                                placeholder="NullPointerException"
                            />
                        </div>
                    </div>

                    <div style={{ marginTop: 'var(--space-md)' }}>
                        <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                            Context Lines: {remoteConfig.contextLines}
                        </label>
                        <input
                            type="range"
                            min="10"
                            max="500"
                            value={remoteConfig.contextLines}
                            onChange={(e) => updateRemoteConfig('contextLines', parseInt(e.target.value))}
                            style={{ width: '100%' }}
                        />
                    </div>
                </div>
            )}

            {/* Error display */}
            {error && (
                <div className="card" style={{ background: 'rgba(239, 68, 68, 0.1)', borderColor: 'var(--accent-error)', marginTop: 'var(--space-lg)' }}>
                    <p style={{ color: 'var(--accent-error)' }}>⚠️ {error}</p>
                </div>
            )}

            {/* Analysis Results */}
            {analysis && (
                <div style={{ marginTop: 'var(--space-lg)' }}>
                    <h2 style={{ fontSize: '1.25rem', marginBottom: 'var(--space-lg)' }}>Analysis Results</h2>

                    {/* Error Info */}
                    {analysis.error_info && Object.keys(analysis.error_info).length > 0 && (
                        <div className="card" style={{ marginBottom: 'var(--space-lg)' }}>
                            <h3 className="card-title" style={{ marginBottom: 'var(--space-md)' }}>Error Information</h3>
                            <div className="grid grid-2">
                                {analysis.error_info.exception_type && (
                                    <div>
                                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Exception Type</span>
                                        <div style={{ color: 'var(--accent-error)', fontFamily: 'var(--font-mono)' }}>
                                            {analysis.error_info.exception_type}
                                        </div>
                                    </div>
                                )}
                                {analysis.error_info.class_name && (
                                    <div>
                                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Class</span>
                                        <div style={{ fontFamily: 'var(--font-mono)' }}>
                                            {analysis.error_info.class_name}
                                        </div>
                                    </div>
                                )}
                                {analysis.error_info.method && (
                                    <div>
                                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Method</span>
                                        <div style={{ fontFamily: 'var(--font-mono)' }}>
                                            {analysis.error_info.method}
                                        </div>
                                    </div>
                                )}
                                {analysis.error_info.line && (
                                    <div>
                                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Line</span>
                                        <div>{analysis.error_info.line}</div>
                                    </div>
                                )}
                            </div>
                            {analysis.error_info.message && (
                                <div style={{ marginTop: 'var(--space-md)' }}>
                                    <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Message</span>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.875rem' }}>
                                        {analysis.error_info.message}
                                    </div>
                                </div>
                            )}
                        </div>
                    )}

                    {/* Affected Tables */}
                    {analysis.affected_tables && analysis.affected_tables.length > 0 && (
                        <div className="card" style={{ marginBottom: 'var(--space-lg)' }}>
                            <h3 className="card-title" style={{ marginBottom: 'var(--space-md)' }}>Affected Tables</h3>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-sm)' }}>
                                {analysis.affected_tables.map((table, idx) => (
                                    <span key={idx} className="badge badge-warning">{table}</span>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Analysis */}
                    <div className="card" style={{ marginBottom: 'var(--space-lg)' }}>
                        <h3 className="card-title" style={{ marginBottom: 'var(--space-md)' }}>AI Analysis</h3>
                        <div style={{ lineHeight: 1.7 }}>
                            <ReactMarkdown>{analysis.analysis}</ReactMarkdown>
                        </div>
                    </div>

                    {/* Suggested Fixes */}
                    {analysis.suggested_fixes && analysis.suggested_fixes.length > 0 && (
                        <div className="card" style={{ background: 'rgba(16, 185, 129, 0.1)', borderColor: 'var(--accent-success)' }}>
                            <h3 className="card-title" style={{ marginBottom: 'var(--space-md)', color: 'var(--accent-success)' }}>
                                💡 Suggested Fixes
                            </h3>
                            <ul style={{ paddingLeft: 'var(--space-lg)', lineHeight: 1.8 }}>
                                {analysis.suggested_fixes.map((fix, idx) => (
                                    <li key={idx}>{fix}</li>
                                ))}
                            </ul>
                        </div>
                    )}

                    {/* Related Code */}
                    {analysis.related_code && analysis.related_code.length > 0 && (
                        <div className="card" style={{ marginTop: 'var(--space-lg)' }}>
                            <h3 className="card-title" style={{ marginBottom: 'var(--space-md)' }}>Related Code</h3>
                            {analysis.related_code.slice(0, 3).map((code, idx) => (
                                <div key={idx} style={{ marginBottom: 'var(--space-md)', paddingBottom: 'var(--space-md)', borderBottom: idx < 2 ? '1px solid var(--border-color)' : 'none' }}>
                                    <div style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-accent)', marginBottom: 'var(--space-xs)' }}>
                                        {code.metadata?.class_name || 'Unknown Class'}
                                    </div>
                                    <pre style={{ fontSize: '0.75rem', maxHeight: '150px', overflow: 'auto' }}>
                                        <code>{code.content}</code>
                                    </pre>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

export default LogsPage
