"""
Encryption and decryption utilities for sensitive data.
"""

import json
import logging
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)


class EncryptionService:
    """Handles data encryption and decryption using Fernet."""

    def __init__(self, encryption_key):
        """
        Initialize encryption service.

        Args:
            encryption_key: Fernet key (bytes)
        """
        if not encryption_key:
            raise ValueError("Encryption key is required")
        self.cipher = Fernet(encryption_key)

    def encrypt_data(self, data):
        """
        Encrypt data dictionary to bytes.

        Args:
            data: Dictionary to encrypt

        Returns:
            bytes: Encrypted data
        """
        try:
            json_data = json.dumps(data)
            encrypted_data = self.cipher.encrypt(json_data.encode())
            return encrypted_data
        except Exception as e:
            logger.error(f"Encryption error: {str(e)}")
            raise

    def decrypt_data(self, encrypted_data):
        """
        Decrypt bytes back to dictionary.

        Args:
            encrypted_data: Encrypted bytes

        Returns:
            dict: Decrypted data, or None if decryption fails
        """
        try:
            decrypted_data = self.cipher.decrypt(encrypted_data).decode()
            return json.loads(decrypted_data)
        except Exception as e:
            logger.error(f"Decryption error: {str(e)}")
            return None

    @staticmethod
    def generate_key():
        """
        Generate a new Fernet encryption key.

        Returns:
            str: Base64-encoded key
        """
        return Fernet.generate_key().decode()
