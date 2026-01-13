import { useState, useEffect, useRef } from 'react'
import { diagramsApi } from '../api'
import mermaid from 'mermaid'

// Initialize mermaid
mermaid.initialize({
    startOnLoad: false,
    theme: 'default',
    securityLevel: 'loose',
    flowchart: {
        useMaxWidth: true,
        htmlLabels: true,
        curve: 'basis'
    }
})

function MermaidDiagram({ code, id }) {
    const containerRef = useRef(null)
    const [error, setError] = useState(null)

    useEffect(() => {
        if (!code || !containerRef.current) return

        const renderDiagram = async () => {
            try {
                setError(null)
                const uniqueId = `mermaid-${id}-${Date.now()}`
                const { svg } = await mermaid.render(uniqueId, code)
                containerRef.current.innerHTML = svg
            } catch (err) {
                console.error('Mermaid render error:', err)
                setError(err.message)
            }
        }

        renderDiagram()
    }, [code, id])

    if (error) {
        return (
            <div className="card" style={{ background: 'rgba(239, 68, 68, 0.1)' }}>
                <p style={{ color: 'var(--accent-error)' }}>Failed to render diagram: {error}</p>
                <pre style={{ marginTop: 'var(--space-md)', fontSize: '0.75rem' }}>{code}</pre>
            </div>
        )
    }

    return (
        <div className="diagram-container" ref={containerRef}>
            <div className="spinner" style={{ margin: '0 auto' }}></div>
        </div>
    )
}

function DiagramsPage() {
    const [activeTab, setActiveTab] = useState('er')
    const [diagram, setDiagram] = useState(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(null)
    const [className, setClassName] = useState('')
    const [endpointName, setEndpointName] = useState('')

    async function loadDiagram(type) {
        setLoading(true)
        setError(null)
        setDiagram(null)

        try {
            let data
            switch (type) {
                case 'er':
                    data = await diagramsApi.getEntityRelationship()
                    break
                case 'component':
                    data = await diagramsApi.getComponent()
                    break
                case 'class':
                    if (!className.trim()) {
                        setError('Please enter a class name')
                        setLoading(false)
                        return
                    }
                    data = await diagramsApi.getClass(className.trim())
                    break
                case 'sequence':
                    if (!endpointName.trim()) {
                        setError('Please enter an endpoint name')
                        setLoading(false)
                        return
                    }
                    data = await diagramsApi.getSequence(endpointName.trim())
                    break
                default:
                    throw new Error('Unknown diagram type')
            }

            setDiagram(data)
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        if (activeTab === 'er' || activeTab === 'component') {
            loadDiagram(activeTab)
        }
    }, [activeTab])

    const tabs = [
        { id: 'er', label: 'Entity Relationship' },
        { id: 'component', label: 'Components' },
        { id: 'class', label: 'Class Diagram' },
        { id: 'sequence', label: 'Sequence Diagram' },
    ]

    return (
        <div>
            <div className="tabs">
                {tabs.map(tab => (
                    <button
                        key={tab.id}
                        className={`tab ${activeTab === tab.id ? 'active' : ''}`}
                        onClick={() => setActiveTab(tab.id)}
                    >
                        {tab.label}
                    </button>
                ))}
            </div>

            {/* Class diagram input */}
            {activeTab === 'class' && (
                <div className="card" style={{ marginBottom: 'var(--space-lg)' }}>
                    <div style={{ display: 'flex', gap: 'var(--space-md)', alignItems: 'flex-end' }}>
                        <div style={{ flex: 1 }}>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Class Name
                            </label>
                            <input
                                type="text"
                                value={className}
                                onChange={(e) => setClassName(e.target.value)}
                                placeholder="e.g., UserService, OrderController"
                            />
                        </div>
                        <button
                            className="btn btn-primary"
                            onClick={() => loadDiagram('class')}
                            disabled={loading}
                        >
                            Generate Diagram
                        </button>
                    </div>
                </div>
            )}

            {/* Sequence diagram input */}
            {activeTab === 'sequence' && (
                <div className="card" style={{ marginBottom: 'var(--space-lg)' }}>
                    <div style={{ display: 'flex', gap: 'var(--space-md)', alignItems: 'flex-end' }}>
                        <div style={{ flex: 1 }}>
                            <label style={{ display: 'block', marginBottom: 'var(--space-xs)', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                Endpoint or Method Name
                            </label>
                            <input
                                type="text"
                                value={endpointName}
                                onChange={(e) => setEndpointName(e.target.value)}
                                placeholder="e.g., /users, createOrder, login"
                            />
                        </div>
                        <button
                            className="btn btn-primary"
                            onClick={() => loadDiagram('sequence')}
                            disabled={loading}
                        >
                            Generate Diagram
                        </button>
                    </div>
                </div>
            )}

            {/* Error display */}
            {error && (
                <div className="card" style={{ background: 'rgba(239, 68, 68, 0.1)', borderColor: 'var(--accent-error)', marginBottom: 'var(--space-lg)' }}>
                    <p style={{ color: 'var(--accent-error)' }}>⚠️ {error}</p>
                    <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginTop: 'var(--space-sm)' }}>
                        Make sure the repository has been analyzed first.
                    </p>
                </div>
            )}

            {/* Loading state */}
            {loading && (
                <div className="empty-state">
                    <div className="spinner" style={{ margin: '0 auto' }}></div>
                    <p style={{ marginTop: 'var(--space-md)' }}>Generating diagram...</p>
                </div>
            )}

            {/* Diagram display */}
            {diagram && !loading && (
                <div className="card">
                    <div className="card-header">
                        <h3 className="card-title">{diagram.diagram_type || activeTab} Diagram</h3>
                        <button
                            className="btn btn-secondary"
                            onClick={() => {
                                navigator.clipboard.writeText(diagram.mermaid_code)
                            }}
                        >
                            Copy Code
                        </button>
                    </div>

                    <MermaidDiagram code={diagram.mermaid_code} id={activeTab} />

                    {/* Additional info */}
                    {diagram.entities && diagram.entities.length > 0 && (
                        <div style={{ marginTop: 'var(--space-lg)' }}>
                            <h4 style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginBottom: 'var(--space-sm)' }}>
                                Entities in Diagram
                            </h4>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-xs)' }}>
                                {diagram.entities.map((entity, idx) => (
                                    <span key={idx} className="badge badge-info">{entity}</span>
                                ))}
                            </div>
                        </div>
                    )}

                    {diagram.components && (
                        <div style={{ marginTop: 'var(--space-lg)' }}>
                            <h4 style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginBottom: 'var(--space-sm)' }}>
                                Components
                            </h4>
                            <div className="grid grid-4">
                                {Object.entries(diagram.components).map(([type, items]) => (
                                    <div key={type}>
                                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 'var(--space-xs)' }}>
                                            {type.toUpperCase()}
                                        </div>
                                        <div style={{ fontSize: '0.875rem' }}>{items.length} items</div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* Empty state */}
            {!diagram && !loading && !error && (activeTab === 'class' || activeTab === 'sequence') && (
                <div className="empty-state">
                    <div className="empty-state-icon">📊</div>
                    <h3>Generate a Diagram</h3>
                    <p>
                        Enter a {activeTab === 'class' ? 'class name' : 'endpoint'} above and click "Generate Diagram" to visualize it.
                    </p>
                </div>
            )}
        </div>
    )
}

export default DiagramsPage
