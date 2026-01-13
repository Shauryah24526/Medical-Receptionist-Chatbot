"""
Appointment model and business logic.
"""

import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class AppointmentService:
    """Handles appointment-related operations."""

    def __init__(self, db_collection, encryption_service):
        """
        Initialize appointment service.

        Args:
            db_collection: MongoDB collection
            encryption_service: EncryptionService instance
        """
        self.collection = db_collection
        self.encryption = encryption_service

    def create_appointment(self, data):
        """
        Create a new appointment.

        Args:
            data: Dictionary with appointment details

        Returns:
            tuple: (success, message, appointment_data)
        """
        try:
            # Add timestamps
            appointment_data = {
                **data,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": None,
            }

            # Encrypt and store
            encrypted_data = self.encryption.encrypt_data(appointment_data)
            result = self.collection.insert_one({"data": encrypted_data})

            if result.inserted_id:
                logger.info(f"Appointment created: {result.inserted_id}")
                appointment_data["_mongo_id"] = str(result.inserted_id)
                message = (
                    f"Appointment for {data['name']} with {data['person']} "
                    f"on {data['date']} at {data['time']} booked successfully!"
                )
                return True, message, appointment_data
            else:
                return False, "Failed to create appointment", None

        except Exception as e:
            logger.error(f"Error creating appointment: {e}")
            return False, f"Error: {str(e)}", None

    def get_all_appointments(self):
        """
        Retrieve all appointments from database.

        Returns:
            list: List of decrypted appointment dictionaries
        """
        try:
            appointments_cursor = self.collection.find()
            decrypted_appointments = []

            for appointment_doc in appointments_cursor:
                try:
                    if "data" in appointment_doc:
                        decrypted_data = self.encryption.decrypt_data(
                            appointment_doc["data"]
                        )
                        if decrypted_data:
                            decrypted_data["_mongo_id"] = str(appointment_doc["_id"])
                            decrypted_appointments.append(decrypted_data)
                        else:
                            logger.warning(
                                f"Failed to decrypt appointment {appointment_doc.get('_id')}"
                            )
                except Exception as e:
                    logger.error(f"Error processing appointment: {e}")

            return decrypted_appointments

        except Exception as e:
            logger.error(f"Error retrieving appointments: {e}")
            return []

    def search_appointments(self, query):
        """
        Search appointments by name, phone, or date.

        Args:
            query: Search query string

        Returns:
            list: List of matching appointments
        """
        try:
            all_appointments = self.get_all_appointments()
            query_lower = query.lower()
            results = []

            for appointment in all_appointments:
                # Search in multiple fields
                if (
                    query_lower in appointment.get("name", "").lower()
                    or query in appointment.get("phone", "")
                    or query == appointment.get("date", "")
                ):
                    results.append(appointment)

            return results

        except Exception as e:
            logger.error(f"Error searching appointments: {e}")
            return []

    def check_conflict(self, date, time, person):
        """
        Check if there's a conflicting appointment.

        Args:
            date: Appointment date
            time: Appointment time
            person: Person to meet with

        Returns:
            bool: True if conflict exists, False otherwise
        """
        try:
            all_appointments = self.get_all_appointments()

            for appointment in all_appointments:
                if (
                    appointment.get("date") == date
                    and appointment.get("time") == time
                    and appointment.get("person", "").lower() == person.lower()
                ):
                    return True

            return False

        except Exception as e:
            logger.error(f"Error checking conflicts: {e}")
            return False
