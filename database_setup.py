import sqlite3

# Connect to SQLite database (creates file if it doesn't exist)
conn = sqlite3.connect("appointments.db")
cursor = conn.cursor()

# Create a table for storing appointments
cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        date TEXT
    )
""")

conn.commit()
conn.close()

print("✅ Database and table created successfully!")