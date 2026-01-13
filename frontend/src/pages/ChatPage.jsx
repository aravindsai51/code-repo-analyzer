import { useState, useRef, useEffect } from 'react'
import { chatApi } from '../api'
import ReactMarkdown from 'react-markdown'

function ChatPage() {
    const [messages, setMessages] = useState([])
    const [input, setInput] = useState('')
    const [loading, setLoading] = useState(false)
    const [filterType, setFilterType] = useState('')
    const messagesEndRef = useRef(null)

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages])

    async function handleSubmit(e) {
        e.preventDefault()
        if (!input.trim() || loading) return

        const question = input.trim()
        setInput('')
        setLoading(true)

        // Add user message
        setMessages(prev => [...prev, { role: 'user', content: question }])

        try {
            const response = await chatApi.ask(question, filterType || null)

            // Add assistant message
            setMessages(prev => [...prev, {
                role: 'assistant',
                content: response.answer,
                sources: response.sources
            }])
        } catch (error) {
            setMessages(prev => [...prev, {
                role: 'assistant',
                content: `Error: ${error.message}. Make sure the repository has been analyzed first.`,
                isError: true
            }])
        } finally {
            setLoading(false)
        }
    }

    async function handleClearChat() {
        try {
            await chatApi.clearConversation()
            setMessages([])
        } catch (error) {
            console.error('Failed to clear chat:', error)
        }
    }

    return (
        <div className="chat-container">
            <div className="chat-messages">
                {messages.length === 0 && (
                    <div className="empty-state">
                        <div className="empty-state-icon">💬</div>
                        <h3>Ask Questions About Your Code</h3>
                        <p>
                            Ask anything about your Java codebase. Examples:
                            <br /><br />
                            • "What does the UserService do?"
                            <br />
                            • "Which tables are used by OrderController?"
                            <br />
                            • "How does authentication work?"
                            <br />
                            • "Show me the flow for creating an order"
                        </p>
                    </div>
                )}

                {messages.map((msg, idx) => (
                    <div key={idx} className={`chat-message ${msg.role}`}>
                        <div className="chat-avatar">
                            {msg.role === 'user' ? 'U' : 'AI'}
                        </div>
                        <div>
                            <div className={`chat-bubble ${msg.isError ? 'error' : ''}`} style={msg.isError ? { borderColor: 'var(--accent-error)' } : {}}>
                                <ReactMarkdown
                                    components={{
                                        code: ({ inline, children }) =>
                                            inline
                                                ? <code>{children}</code>
                                                : <pre><code>{children}</code></pre>
                                    }}
                                >
                                    {msg.content}
                                </ReactMarkdown>
                            </div>

                            {msg.sources && msg.sources.length > 0 && (
                                <div className="sources-panel">
                                    <div className="sources-title">📎 Sources</div>
                                    {msg.sources.slice(0, 3).map((source, sidx) => (
                                        <div key={sidx} className="source-item">
                                            <span className="source-file">
                                                {source.class_name || source.file_path?.split('/').pop() || 'Unknown'}
                                            </span>
                                            {source.chunk_type && (
                                                <span className="badge badge-info" style={{ marginLeft: 'var(--space-sm)' }}>
                                                    {source.chunk_type}
                                                </span>
                                            )}
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                ))}

                {loading && (
                    <div className="chat-message assistant">
                        <div className="chat-avatar">AI</div>
                        <div className="chat-bubble">
                            <span className="spinner" style={{ marginRight: 'var(--space-sm)' }}></span>
                            Thinking...
                        </div>
                    </div>
                )}

                <div ref={messagesEndRef} />
            </div>

            <div className="chat-input-container">
                <div style={{ display: 'flex', gap: 'var(--space-md)', marginBottom: 'var(--space-sm)' }}>
                    <select
                        value={filterType}
                        onChange={(e) => setFilterType(e.target.value)}
                        style={{ width: 'auto', flex: 'none' }}
                    >
                        <option value="">All Components</option>
                        <option value="entity">Entities Only</option>
                        <option value="service">Services Only</option>
                        <option value="repository">Repositories Only</option>
                        <option value="controller">Controllers Only</option>
                    </select>
                    <button
                        className="btn btn-secondary"
                        onClick={handleClearChat}
                        style={{ marginLeft: 'auto' }}
                    >
                        Clear Chat
                    </button>
                </div>

                <form onSubmit={handleSubmit} className="chat-input-wrapper">
                    <textarea
                        className="chat-input"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        placeholder="Ask a question about your code..."
                        onKeyDown={(e) => {
                            if (e.key === 'Enter' && !e.shiftKey) {
                                e.preventDefault()
                                handleSubmit(e)
                            }
                        }}
                        rows={1}
                    />
                    <button
                        type="submit"
                        className="chat-send-btn"
                        disabled={!input.trim() || loading}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20">
                            <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
                        </svg>
                    </button>
                </form>
            </div>
        </div>
    )
}

export default ChatPage
