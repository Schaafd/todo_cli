/**
 * API Client for Todo CLI PWA
 * 
 * This module provides a JavaScript client for interacting with the Todo CLI REST API.
 */

class TodoAPI {
    constructor(baseURL = '') {
        // Use configuration if available, otherwise default to current origin
        this.baseURL = baseURL || (typeof ENV !== 'undefined' ? ENV.API_BASE_URL : window.location.origin);
        this.config = typeof ENV !== 'undefined' ? ENV.API : {
            TIMEOUT: 10000,
            RETRY_ATTEMPTS: 3,
            RETRY_DELAY: 1000
        };
        this.headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        };
    }

    async request(endpoint, options = {}, retryCount = 0) {
        const url = this.baseURL + endpoint;
        const config = {headers: this.headers, ...options};
        const method = (config.method || 'GET').toUpperCase();
        const safeRead = method === 'GET' || method === 'HEAD';
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), this.config.TIMEOUT);
        try {
            const response = await fetch(url, {
                ...config,
                cache: 'no-store',
                signal: controller.signal
            });
            if (!response.ok) {
                const errorData = await response.json().catch(() => null);
                const error = new Error(errorData?.detail || `HTTP ${response.status}: ${response.statusText}`);
                error.status = response.status;
                error.response = errorData;
                throw error;
            }

            // Handle empty responses (like DELETE)
            const contentType = response.headers.get('content-type');
            if (contentType && contentType.includes('application/json')) {
                return await response.json();
            }
            return null;
        } catch (error) {
            // A timed-out write could already be committed. Never repeat it automatically.
            if (safeRead && retryCount < this.config.RETRY_ATTEMPTS && this.shouldRetry(error)) {
                clearTimeout(timeoutId);
                await this.delay(this.config.RETRY_DELAY * (retryCount + 1));
                return this.request(endpoint, options, retryCount + 1);
            }
            if (!error.status) {
                // A browser timeout can be a DOMException with a read-only message.
                const unavailable = new Error(safeRead
                    ? 'Cannot reach the local server. Check the connection and refresh.'
                    : 'Could not confirm this change. Refresh and check your data before trying again.');
                unavailable.isNetworkError = true;
                throw unavailable;
            }
            throw error;
        } finally {
            clearTimeout(timeoutId);
        }
    }
    
    shouldRetry(error) {
        // Retry on network errors or 5xx server errors
        return error.name === 'AbortError' || 
               error.name === 'TypeError' || 
               (error.status >= 500 && error.status < 600);
    }
    
    delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // Task endpoints
    async getTasks(filters = {}) {
        const params = new URLSearchParams();
        
        if (filters.context) params.append('context', filters.context);
        if (filters.project) params.append('project', filters.project);
        if (filters.status) params.append('status', filters.status);
        if (filters.search) params.append('search', filters.search);
        if (filters.board) params.append('board', 'true');

        const queryString = params.toString();
        const endpoint = `/api/tasks${queryString ? `?${queryString}` : ''}`;
        
        return this.request(endpoint);
    }

    async getTask(taskId) {
        return this.request(`/api/tasks/${taskId}`);
    }

    async createTask(taskData) {
        return this.request('/api/tasks', {
            method: 'POST',
            body: JSON.stringify(taskData)
        });
    }

    async updateTask(taskId, taskData) {
        return this.request(`/api/tasks/${taskId}`, {
            method: 'PUT',
            body: JSON.stringify(taskData)
        });
    }

    async deleteTask(taskId) {
        return this.request(`/api/tasks/${taskId}`, {
            method: 'DELETE'
        });
    }

    async toggleTask(taskId) {
        const task = await this.getTask(taskId);
        const newStatus = task.status === 'completed' ? 'pending' : 'completed';
        
        return this.updateTask(taskId, { status: newStatus });
    }

    // Context endpoints
    async getContexts() {
        return this.request('/api/contexts');
    }

    // Tag endpoints
    async getTags() {
        return this.request('/api/tags');
    }

    // Backup endpoints
    async getBackups() {
        return this.request('/api/backups');
    }

    async createBackup() {
        return this.request('/api/backups', {
            method: 'POST'
        });
    }

    async restoreBackup(filename) {
        return this.request(`/api/backups/${encodeURIComponent(filename)}/restore`, {
            method: 'POST'
        });
    }

    // Project endpoints
    async getProjects() {
        return this.request('/api/projects');
    }

    // Health check
    async healthCheck() {
        return this.request('/health');
    }
}

// Create global API instance
const api = new TodoAPI();

// Export for potential module usage
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { TodoAPI, api };
}