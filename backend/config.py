"""
Configuration management for the Medical Chatbot application.
Loads settings from environment variables for security.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    # MongoDB Configuration
    MONGODB_URI = os.getenv("MONGODB_URI", "")
    DB_NAME = os.getenv("DB_NAME", "reception_db")
    COLLECTION_NAME = os.getenv("COLLECTION_NAME", "appointments")

    # Security Configuration
    ENCRYPTION_KEY = (
        os.getenv("ENCRYPTION_KEY", "").encode()
        if os.getenv("ENCRYPTION_KEY")
        else None
    )
    FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", os.urandom(24))

    # Employee Credentials (in production, move to database)
    ADMIN_ID = os.getenv("ADMIN_ID", "admin123")
    RECEPTIONIST_ID = os.getenv("RECEPTIONIST_ID", "reception2025")

    # Flask Configuration
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"
    FLASK_PORT = int(os.getenv("FLASK_PORT", 5000))
    FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")

    # Language Support
    SUPPORTED_LANGUAGES = {
        "en": "English",
        "hi": "Hindi",
        "fr": "French",
        "es": "Spanish",
        "de": "German",
    }

    @classmethod
    def validate(cls):
        """Validate that required configuration is present."""
        errors = []

        if not cls.MONGODB_URI:
            errors.append("MONGODB_URI is required")
        if not cls.ENCRYPTION_KEY:
            errors.append("ENCRYPTION_KEY is required")

        if errors:
            raise ValueError(f"Configuration errors: {', '.join(errors)}")

    @classmethod
    def get_employee_ids(cls):
        """Get employee ID to role mapping."""
        return {cls.ADMIN_ID: "Admin", cls.RECEPTIONIST_ID: "Receptionist"}
