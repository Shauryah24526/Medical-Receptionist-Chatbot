// Configuration for the chatbot frontend
const CONFIG = {
    // API endpoint - change this in production
    API_URL: window.location.origin + '/chat',
    
    // Development mode
    DEV_MODE: window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1',
    
    // Supported languages
    LANGUAGES: {
        'en': 'English',
        'hi': 'Hindi',
        'fr': 'French',
        'es': 'Spanish',
        'de': 'German'
    }
};

// Export for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CONFIG;
}
