// appointments-playground.mongodb

// Step 1: Select the database
// This switches to the 'reception_db' database, which your script uses.
use('reception_db');

// Step 2: Verify the database and collection
// Check if the 'appointments' collection exists.


// Step 3: Import JSON Data
// Since the playground can't directly read a JSON file, copy the contents of 'appointments.json'
// and paste them here as a JavaScript array.
// Replace the array below with your actual JSON data from 'appointments.json'.
const jsonData = [
    {
        "name": "Naman",
        "phone": "1234567890",
        "email": "naman@example.com",
        "date": "2025-03-20",
        "time": "14:00",
        "person": "John"
    },
    {
        "name": "Alice",
        "phone": "9876543210",
        "email": "alice@example.com",
        "date": "2025-03-21",
        "time": "10:00",
        "person": "HR"
    }
];

// Insert the JSON data into the 'appointments' collection.
// This is equivalent to the 'collection.insert_many(data)' in your migration script.
db.appointments.insertMany(jsonData);

// Verify the insertion by retrieving all documents.
db.appointments.find().pretty();

// Step 4: Book an Appointment (Equivalent to book_appointment)
// Insert a new appointment document into the 'appointments' collection.
db.appointments.insertOne({
    "name": "Bob",
    "phone": "5555555555",
    "email": "bob@example.com",
    "date": "2025-03-22",
    "time": "11:00",
    "person": "Manager"
});

// Verify the insertion by retrieving the new document.
db.appointments.find({ "name": "Bob" }).pretty();

// Step 5: Show All Appointments (Equivalent to show_appointments)
// Retrieve all documents in the 'appointments' collection.
// In your script, this is restricted to users with specific employee IDs (e.g., admin123).
db.appointments.find().pretty();

// Step 6: Reschedule an Appointment (Equivalent to reschedule_appointment)
// Update an existing appointment with new date, time, and person.
// This matches on name, phone, old date, and old time, then updates the fields.
db.appointments.updateOne(
    {
        "name": "Naman",
        "phone": "1234567890",
        "date": "2025-03-20",
        "time": "14:00"
    },
    {
        $set: {
            "date": "2025-03-21",
            "time": "15:00",
            "person": "Jane"
        }
    }
);

// Verify the update by retrieving the updated document.
db.appointments.find({ "name": "Naman" }).pretty();

// Step 7: Cancel an Appointment (Equivalent to cancel_appointment)
// Delete an appointment based on specific criteria (name, phone, date, time, person).
db.appointments.deleteOne({
    "name": "Alice",
    "phone": "9876543210",
    "date": "2025-03-21",
    "time": "10:00",
    "person": "HR"
});

// Verify the deletion by checking if the document still exists.
db.appointments.find({ "name": "Alice" });

// Step 8: Generate Visitor Data (Equivalent to generate_visitor_pdf)
// Retrieve all appointments for a specific visitor (e.g., Naman).
// In your script, this data is used to generate a PDF.
db.appointments.find({ "name": "Naman" }).pretty();

// Step 9: Debug the Database Setup
// List all databases to confirm you have access.


// Count the number of documents in the 'appointments' collection.
db.appointments.countDocuments();

// Step 10: Clean Up (Optional)
// If you want to remove test data, you can drop the collection.
// Uncomment the line below to drop the 'appointments' collection.
// db.appointments.drop();