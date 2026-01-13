"""
Input validation utilities for appointment data.
"""

import re
from datetime import datetime


def validate_date(date_str):
    """
    Validate date string in YYYY-MM-DD format.

    Args:
        date_str: Date string to validate

    Returns:
        bool: True if valid, False otherwise
    """
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


def validate_time(time_str):
    """
    Validate time string in HH:MM format (24-hour).

    Args:
        time_str: Time string to validate

    Returns:
        bool: True if valid, False otherwise
    """
    if not time_str:
        return False
    return re.fullmatch(r"[0-2][0-9]:[0-5][0-9]", time_str) is not None


def validate_phone(phone_str):
    """
    Validate phone number (10 digits).

    Args:
        phone_str: Phone string to validate

    Returns:
        bool: True if valid, False otherwise
    """
    if not phone_str:
        return False
    return re.fullmatch(r"\d{10}", phone_str) is not None


def validate_email(email_str):
    """
    Validate email address format.

    Args:
        email_str: Email string to validate

    Returns:
        bool: True if valid, False otherwise
    """
    if not email_str:
        return False
    return re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email_str) is not None


def validate_appointment_data(data):
    """
    Validate all required fields for an appointment.

    Args:
        data: Dictionary containing appointment data

    Returns:
        tuple: (is_valid, error_message)
    """
    required_fields = ["name", "phone", "email", "date", "time", "person"]

    # Check required fields exist
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f"Missing required field: {field}"

    # Validate phone
    if not validate_phone(data["phone"]):
        return False, "Invalid phone number format (10 digits required)"

    # Validate email
    if not validate_email(data["email"]):
        return False, "Invalid email format"

    # Validate date
    if not validate_date(data["date"]):
        return False, "Invalid date format (YYYY-MM-DD required)"

    # Validate time
    if not validate_time(data["time"]):
        return False, "Invalid time format (HH:MM required)"

    return True, None
