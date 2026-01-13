from pymongo import MongoClient

# Replace with your connection string
connection_string = "mongodb+srv://ABC123:ABC12345@cluster0.zozv8.mongodb.net/reception_db?retryWrites=true&w=majority"

try:
    client = MongoClient(connection_string)
    # Test the connection by listing databases
    print("Connected successfully! Databases:", client.list_database_names())
    client.close()
except Exception as e:
    print(f"Connection failed: {str(e)}")

#mongodb+srv://ABC123:ABC12345@cluster0.b9dwa.mongodb.net/reception_db?retryWrites=true&w=majority&authSource=admin