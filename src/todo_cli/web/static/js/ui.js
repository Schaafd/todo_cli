/**
 * UI Utilities for Todo CLI PWA
 * 
 * This module provides utility functions for managing UI interactions and state.
 */

class UIUtils {
    constructor() {
        this.loadingElement = document.getElementById('loading');
        this.toastContainer = document.getElementById('toast-container');
    }

    // Loading indicator
    showLoading() {
        if (this.loadingElement) {
            this.loadingElement.classList.add('show');
        }
    }

    hideLoading() {
        if (this.loadingElement) {
            this.loadingElement.classList.remove('show');
        }
    }

    // Toast notifications
    showToast(message, type = 'info', duration = 5000) {
        if (!this.toastContainer) return;

        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;

        this.toastContainer.appendChild(toast);

        // Auto-remove after duration
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, duration);

        return toast;
    }

    showSuccess(message, duration) {
        return this.showToast(message, 'success', duration);
    }

    showError(message, duration) {
        return this.showToast(message, 'error', duration);
    }

    showWarning(message, duration) {
        return this.showToast(message, 'warning', duration);
    }

    // Modal management
    showModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.add('show');
            
            // Focus first input if available
            const firstInput = modal.querySelector('input, textarea, select');
            if (firstInput) {
                firstInput.focus();
            }
        }
    }

    hideModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.remove('show');
        }
    }

    hideAllModals() {
        const modals = document.querySelectorAll('.modal.show');
        modals.forEach(modal => modal.classList.remove('show'));
    }

    // View management
    showView(viewId) {
        // Hide all views
        const views = document.querySelectorAll('.view');
        views.forEach(view => view.classList.remove('active'));

        // Show target view
        const targetView = document.getElementById(viewId);
        if (targetView) {
            targetView.classList.add('active');
        }

        // Update navigation
        this.updateNavigation(viewId);
    }

    updateNavigation(activeView) {
        const navLinks = document.querySelectorAll('.nav-link');
        navLinks.forEach(link => {
            link.classList.remove('active');
            if (link.dataset.view === activeView.replace('-view', '')) {
                link.classList.add('active');
            }
        });
    }

    // Form utilities
    getFormData(formId) {
        const form = document.getElementById(formId);
        if (!form) return null;

        const formData = new FormData(form);
        const data = {};

        for (const [key, value] of formData.entries()) {
            data[key] = value;
        }

        return data;
    }

    setFormData(formId, data) {
        const form = document.getElementById(formId);
        if (!form) {
            console.warn('Form not found:', formId);
            return;
        }

        Object.keys(data).forEach(key => {
            const element = form.querySelector(`[name="${key}"], #${key}`);
            if (element) {
                if (element.type === 'checkbox') {
                    element.checked = !!data[key];
                } else {
                    const value = data[key] || '';
                    element.value = value;
                    
                    // Debug: Log when setting long values
                    if (typeof ENV !== 'undefined' && ENV.DEBUG && value.length > 50) {
                        console.log(`Setting ${key} with length ${value.length}:`, value.substring(0, 50) + '...');
                    }
                    
                    // Ensure the input properly displays long text
                    if (element.tagName === 'INPUT' && element.type === 'text') {
                        // Scroll to the beginning of the input to show the start of long text
                        element.scrollLeft = 0;
                    }
                }
            } else {
                console.warn(`Form element not found for key: ${key}`);
            }
        });
    }

    clearForm(formId) {
        const form = document.getElementById(formId);
        if (form) {
            form.reset();
        }
    }

    // Task rendering utilities
    renderTask(task) {
        // Validate task data
        if (!task || !task.id || !task.title) {
            console.warn('Invalid task data for rendering:', task);
            return null;
        }
        
        const taskElement = document.createElement('div');
        taskElement.className = `task-item ${task.status || 'pending'}`;
        taskElement.dataset.taskId = String(task.id);

        const priorityClass = task.priority ? `task-priority ${task.priority}` : '';
        const tags = Array.isArray(task.tags) ? task.tags : [];
        const tagsHtml = tags.map(tag => `<span class="task-tag">${this.escapeHtml(String(tag))}</span>`).join('');

        const dueDateHtml = this.deadline(task);

        taskElement.innerHTML = `
            <div class="task-header">
                <h3 class="task-title ${task.status || 'pending'}">${this.escapeHtml(task.title)}</h3>
                <div class="task-actions">
                    <button class="btn btn-sm toggle-task" data-task-id="${task.id}" title="Toggle completion">
                        ${task.status === 'completed' ? '↶' : '✓'}
                    </button>
                    <button class="btn btn-sm edit-task" data-task-id="${task.id}" title="Edit task">✎</button>
                    <button class="btn btn-sm btn-danger delete-task" data-task-id="${task.id}" title="Delete task">✕</button>
                </div>
            </div>
            ${task.description ? `<p class="task-description">${this.escapeHtml(task.description)}</p>` : ''}
            <div class="task-meta">
                ${task.priority ? `<span class="${priorityClass}">${task.priority.toUpperCase()}</span>` : ''}
                ${task.context ? `<span class="task-context">@${this.escapeHtml(task.context)}</span>` : ''}
                ${task.project ? `<span class="task-project">#${this.escapeHtml(task.project)}</span>` : ''}
                ${dueDateHtml}
                <div class="task-tags">${tagsHtml}</div>
            </div>
        `;

        return taskElement;
    }

    deadline(task) {
        if (!task.due_date) return '';
        // A calendar label must not move to the previous day west of UTC.
        const day = task.due_day || String(task.due_date).slice(0, 10);
        const date = new Date(`${day}T${task.due_time || '12:00'}`);
        if (Number.isNaN(date.getTime())) return '';
        let label = date.toLocaleDateString();
        if (task.due_time) {
            label += ' · ' + date.toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
            const lead = task.reminder_minutes;
            if (lead === 0) label += ' · Alert on time';
            else if (Number.isInteger(lead) && lead > 0) {
                const offset = lead % 1440 === 0 ? `${lead / 1440}d` : lead % 60 === 0 ? `${lead / 60}h` : `${lead}m`;
                label += ` · Alert ${offset} before`;
            }
        }
        return `<span class="task-due-date">Due ${this.escapeHtml(label)}</span>`;
    }

    renderBoardTask(task) {
        // Validate task data
        if (!task || !task.id || !task.title) {
            console.warn('Invalid task data for board rendering:', task);
            return null;
        }
        
        const taskElement = document.createElement('div');
        taskElement.className = 'board-task';
        taskElement.dataset.taskId = String(task.id);

        const priorityClass = task.priority ? `task-priority ${task.priority}` : '';
        const tags = Array.isArray(task.tags) ? task.tags : [];
        const tagsHtml = tags.map(tag => `<span class="task-tag">${this.escapeHtml(String(tag))}</span>`).join('');

        taskElement.innerHTML = `
            <div class="board-task-header">
                <h4 class="board-task-title">${this.escapeHtml(task.title)}</h4>
                ${task.priority ? `<span class="${priorityClass}">${this.escapeHtml(task.priority.charAt(0).toUpperCase())}</span>` : ''}
            </div>
            ${task.description ? `<p class="board-task-description">${this.escapeHtml(task.description)}</p>` : ''}
            <div class="board-task-meta">
                ${this.deadline(task)}
                ${task.context ? `<span class="task-context">@${this.escapeHtml(task.context)}</span>` : ''}
                <div class="task-tags">${tagsHtml}</div>
            </div>
        `;

        // Add click handler to edit task with error protection
        taskElement.addEventListener('click', () => {
            try {
                if (window.app && typeof window.app.editTask === 'function') {
                    window.app.editTask(task.id);
                } else {
                    console.warn('App editTask method not available');
                }
            } catch (error) {
                console.error('Error handling board task click:', error);
            }
        });

        return taskElement;
    }

    // Utility functions
    formatDate(dateString) {
        if (!dateString) return '';
        return new Date(dateString).toLocaleDateString();
    }

    formatDateTime(dateString) {
        if (!dateString) return '';
        return new Date(dateString).toLocaleString();
    }

    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }

    // Event delegation helper
    delegate(element, eventType, selector, handler) {
        element.addEventListener(eventType, (event) => {
            if (event.target.matches(selector) || event.target.closest(selector)) {
                const target = event.target.matches(selector) ? event.target : event.target.closest(selector);
                handler.call(target, event);
            }
        });
    }

    // Mobile menu toggle
    toggleMobileMenu() {
        const nav = document.getElementById('nav');
        const menuToggle = document.getElementById('menu-toggle');
        
        if (nav && menuToggle) {
            nav.classList.toggle('show');
        }
    }

    closeMobileMenu() {
        const nav = document.getElementById('nav');
        if (nav) {
            nav.classList.remove('show');
        }
    }

    // Keyboard shortcuts
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Escape key closes modals
            if (e.key === 'Escape') {
                this.hideAllModals();
            }

            // Ctrl/Cmd + K for quick capture
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                this.showModal('quick-capture-modal');
            }

            // Ctrl/Cmd + Enter in forms submits them
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                const form = e.target.closest('form');
                if (form) {
                    e.preventDefault();
                    form.requestSubmit();
                }
            }
        });
    }
    
    // HTML escaping for security
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = String(text);
        return div.innerHTML;
    }
}

// Create global UI utilities instance
const ui = new UIUtils();

// Export for potential module usage
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { UIUtils, ui };
}