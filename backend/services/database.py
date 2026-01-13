"""
Database connection and operations for MongoDB.
"""

import logging
from pymongo import MongoClient
from pymongo.errors import OperationFailure, ConnectionFailure

logger = logging.getLogger(__name__)


class DatabaseService:
    """Handles MongoDB connection and basic operations."""

    def __init__(self, connection_string, db_name, collection_name):
        """
        Initialize database connection.

        Args:
            connection_string: MongoDB connection URI
            db_name: Name of the database
            collection_name: Name of the collection
        """
        self.connection_string = connection_string
        self.db_name = db_name
        self.collection_name = collection_name
        self.client = None
        self.collection = None

    def connect(self):
        """
        Establish connection to MongoDB.

        Returns:
            tuple: (client, collection) if successful

        Raises:
            ConnectionFailure: If connection fails
            OperationFailure: If authentication fails
        """
        try:
            logger.info("Attempting to connect to MongoDB...")
            self.client = MongoClient(
                self.connection_string, serverSelectionTimeoutMS=5000
            )

            # Verify connection is alive
            self.client.admin.command("ping")
            logger.info("Connected to MongoDB successfully!")

            db = self.client[self.db_name]
            self.collection = db[self.collection_name]

            # Test write access
            test_doc = {"test": "connection"}
            result = self.collection.insert_one(test_doc)
            self.collection.delete_one({"_id": result.inserted_id})

            return self.client, self.collection

        except ConnectionFailure as e:
            logger.error(f"MongoDB connection error: {str(e)}")
            print(f"Database connection failed: {str(e)}")
            print("Please check your internet connection and MongoDB Atlas status.")
            raise

        except OperationFailure as e:
            logger.error(f"MongoDB authentication error: {str(e)}")
            print(f"Database authentication failed: {str(e)}")
            print("Please check your MongoDB username and password.")
            raise

        except Exception as e:
            logger.error(f"Unexpected database error: {str(e)}")
            print(f"Database error: {str(e)}")
            raise

    def test_connection(self):
        """Test if database connection is working."""
        try:
            if self.client:
                self.client.admin.command("ping")
                return True
            return False
        except Exception:
            return False
