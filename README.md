# Medical Reception Chatbot

A web-based chatbot application for managing medical appointments at IIIT Delhi's reception. Built as a learning project to explore full-stack development, multilingual support, and secure data handling.

## Features

- **Appointment Management** - Book, cancel, and search appointments
- **Multilingual Support** - Works in 5 languages (English, Hindi, French, Spanish, German)
- **Voice Interaction** - Speech recognition and text-to-speech output
- **Role-Based Access** - Admin and receptionist authentication for sensitive operations
- **Data Security** - Encrypted storage using Fernet symmetric encryption
- **Responsive Design** - Clean web interface that works on desktop and mobile

## Tech Stack

**Backend:**
- Python 3.10+ with Flask web framework
- MongoDB Atlas for cloud database storage
- Fernet encryption for secure data handling
- Google Translate API for multilingual support

**Frontend:**
- HTML5, CSS3, and vanilla JavaScript
- Web Speech API for voice features
- No framework dependencies - just standard browser APIs

## Project Structure

```
Medical-Chatbot/
├── backend/                   # Backend modules (organized and reusable)
│   ├── config.py             # Configuration management
│   ├── models/               # Business logic
│   │   └── appointment.py
│   ├── services/             # Core services
│   │   ├── database.py
│   │   ├── encryption.py
│   │   └── translation.py
│   └── utils/                # Helper functions
│       ├── auth.py
│       └── validation.py
├── chatbot-frontend/         # Web interface
│   ├── index.html
│   ├── css/
│   └── js/
├── app.py                    # Flask application entry point
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variables template
└── README.md
```

## Setup Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/Ronak-IIITD/Medical-Chatbot.git
cd Medical-Chatbot
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# On Windows:
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

```bash
# Copy the example file
cp .env.example .env

# Edit .env and add your settings:
# - MongoDB connection string from MongoDB Atlas
# - Generate encryption key (see below)
# - Set Flask secret key
```

To generate a new encryption key:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 5. Set Up MongoDB

1. Create a free account at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Create a new cluster
3. Get your connection string and add it to `.env`
4. Make sure to whitelist your IP address in MongoDB Atlas

### 6. Run the Application

```bash
python app.py
```

The application will start on `http://localhost:5000`

## Usage

### For Visitors
- **Book appointment** - Type "book" and follow the prompts
- **Use voice** - Click the microphone icon to speak your request
- **Change language** - Select your preferred language from the dropdown

### For Staff (Admin/Receptionist)
- **View all appointments** - Type "show" and authenticate with employee ID
- **Search appointments** - Type "search" to find specific bookings
- **Export data** - Available in JSON, CSV, or PDF formats

### Default Staff Credentials
- Admin ID: `admin123`
- Receptionist ID: `reception2025`

**Note:** Change these in your `.env` file for production use.

## Security Considerations

- All appointment data is encrypted before storing in the database
- Credentials are managed through environment variables (never hardcoded)
- Session management with secure cookies
- Input validation for all user data

**Important:** This is a learning project. For production use, additional security measures would be needed (HTTPS, rate limiting, proper authentication system, etc.).

## Learning Objectives

This project helped me learn:
- Building RESTful APIs with Flask
- Working with MongoDB and NoSQL databases
- Implementing encryption for sensitive data
- Creating multilingual applications
- Organizing code into modular, maintainable structure
- Handling state management in web applications

## Future Improvements

- [ ] Add email/SMS notifications for appointments
- [ ] Implement proper user authentication (JWT tokens)
- [ ] Add unit and integration tests
- [ ] Set up CI/CD pipeline
- [ ] Deploy to cloud platform (Heroku/Railway/Render)
- [ ] Add appointment reminders
- [ ] Create analytics dashboard for admins

## Known Limitations

- Voice recognition requires modern browser (Chrome/Edge recommended)
- Translation quality depends on Google Translate API
- No persistent sessions across server restarts
- Limited to single-instance deployment (no load balancing)

## Contributing

This is a personal learning project, but suggestions and feedback are welcome! Feel free to open an issue if you find bugs or have ideas for improvements.

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Acknowledgments

- Built as a project for IIIT Delhi
- Uses various open-source libraries (see requirements.txt)
- Inspired by real-world reception management needs

---

**Made by a sophomore CS student learning full-stack development**
