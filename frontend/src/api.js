/**
 * API client for communicating with the backend
 */

const API_BASE = '/api';

/**
 * Make an API request
 */
async function request(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;

    const config = {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers,
        },
        ...options,
    };

    if (config.body && typeof config.body === 'object') {
        config.body = JSON.stringify(config.body);
    }

    const response = await fetch(url, config);

    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
}

/**
 * Analysis API
 */
export const analysisApi = {
    // Get analysis status
    getStatus: () => request('/analysis/status'),

    // Start repository analysis
    analyze: (forceReclone = false, forceReindex = false) =>
        request('/analysis/analyze', {
            method: 'POST',
            body: { force_reclone: forceReclone, force_reindex: forceReindex },
        }),

    // Get repository summary
    getSummary: () => request('/analysis/summary'),

    // Get list of classes
    getClasses: (typeFilter = null, limit = 100, offset = 0) => {
        const params = new URLSearchParams({ limit, offset });
        if (typeFilter) params.append('type_filter', typeFilter);
        return request(`/analysis/classes?${params}`);
    },

    // Get list of tables
    getTables: () => request('/analysis/tables'),

    // Reload configuration
    reloadConfig: () => request('/analysis/reload-config', { method: 'POST' }),
};

/**
 * Chat API
 */
export const chatApi = {
    // Ask a question
    ask: (question, filterType = null, nResults = 5) =>
        request('/chat/ask', {
            method: 'POST',
            body: { question, filter_type: filterType, n_results: nResults },
        }),

    // Ask about code flow
    askFlow: (question, includeTables = true) =>
        request('/chat/flow', {
            method: 'POST',
            body: { question, include_tables: includeTables },
        }),

    // Clear conversation
    clearConversation: () =>
        request('/chat/clear', { method: 'POST' }),

    // Search code without LLM
    search: (query, nResults = 10, filterType = null) => {
        const params = new URLSearchParams({ query, n_results: nResults });
        if (filterType) params.append('filter_type', filterType);
        return request(`/chat/search?${params}`);
    },
};

/**
 * Log Analysis API
 */
export const logsApi = {
    // Analyze error log
    analyze: (errorLog, timestamp = null) =>
        request('/logs/analyze', {
            method: 'POST',
            body: { error_log: errorLog, timestamp },
        }),

    // Analyze remote log
    analyzeRemote: (host, port, username, password, logFilePath, timestamp = null, errorPattern = null, contextLines = 50) =>
        request('/logs/analyze-remote', {
            method: 'POST',
            body: {
                host,
                port,
                username,
                password,
                log_file_path: logFilePath,
                timestamp,
                error_pattern: errorPattern,
                context_lines: contextLines,
            },
        }),

    // Parse log content
    parse: (errorLog) =>
        request('/logs/parse', {
            method: 'POST',
            body: { error_log: errorLog },
        }),
};

/**
 * Diagrams API
 */
export const diagramsApi = {
    // Get ER diagram
    getEntityRelationship: () => request('/diagrams/entity-relationship'),

    // Get component diagram
    getComponent: () => request('/diagrams/component-diagram'),

    // Get class diagram
    getClass: (className) => request(`/diagrams/class-diagram/${encodeURIComponent(className)}`),

    // Get sequence diagram
    getSequence: (endpoint) => request(`/diagrams/sequence/${encodeURIComponent(endpoint)}`),
};

/**
 * Health API
 */
export const healthApi = {
    check: () => request('/'),
};
