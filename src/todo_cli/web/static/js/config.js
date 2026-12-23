/**
 * Configuration for Todo CLI PWA
 */

// Environment configuration
const ENV = {
    // Keep workspace requests on the local server.
    API_BASE_URL: window.location.origin,
    
    // Development settings
    DEBUG: false,
    
    // API endpoints
    API_VERSION: 'v1',
    
    // PWA settings
    APP_NAME: 'Todo CLI Web',
    APP_VERSION: '1.0.0',
    
    // Feature flags
    FEATURES: {
        OFFLINE_MODE: true,
        QUICK_CAPTURE: true,
        KEYBOARD_SHORTCUTS: true,
        DARK_MODE: true,
        NOTIFICATIONS: true
    },
    
    // UI settings
    UI: {
        DEFAULT_VIEW: 'list',
        ANIMATION_DURATION: 300,
        DEBOUNCE_DELAY: 300,
        AUTO_SAVE_DELAY: 1000
    },
    
    // API configuration
    API: {
        TIMEOUT: 10000,
        RETRY_ATTEMPTS: 3,
        RETRY_DELAY: 1000
    }
};

// The local workspace is always served from this origin. Never let a
// bookmarked query string redirect task writes or turn on private logging.

// Export configuration
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { ENV };
} else if (typeof window !== 'undefined') {
    window.ENV = ENV;
}