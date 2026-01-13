"""
Authentication utilities for employee access.
"""

import logging

logger = logging.getLogger(__name__)


class AuthService:
    """Handles employee authentication."""

    def __init__(self, employee_ids):
        """
        Initialize authentication service.

        Args:
            employee_ids: Dictionary mapping employee IDs to roles
        """
        self.employee_ids = employee_ids

    def authenticate(self, employee_id):
        """
        Authenticate an employee by ID.

        Args:
            employee_id: Employee ID string

        Returns:
            str: Role name if authenticated, None otherwise
        """
        if employee_id in self.employee_ids:
            role = self.employee_ids[employee_id]
            logger.info(f"Employee authenticated: {role}")
            return role
        logger.warning(f"Authentication failed for ID: {employee_id}")
        return None

    def is_admin(self, employee_id):
        """Check if employee has admin role."""
        role = self.authenticate(employee_id)
        return role == "Admin"

    def is_receptionist(self, employee_id):
        """Check if employee has receptionist role."""
        role = self.authenticate(employee_id)
        return role == "Receptionist"
