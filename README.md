# 🏥 Medical Reception Chatbot

A multilingual AI-powered chatbot for managing appointments at IIIT Delhi's reception. Built as a full-stack application with voice support, real-time translation, and encrypted data storage.

## ✨ Features

- **Appointment Management** - Book, cancel, and reschedule appointments with validation
- **Multilingual Support** - Supports 5 languages (English, Hindi, French, Spanish, German)
- **Voice Input/Output** - Speech recognition for input and Text-to-Speech for responses
- **Role-Based Access** - Separate permissions for Admin and Receptionist
- **Data Security** - Fernet encryption for sensitive appointment data
- **PDF Reports** - Generate and export appointment reports
- **Dual Interface** - Both CLI and web-based interfaces available

## 🛠️ Tech Stack

### Backend
| Technology | Purpose |
|------------|---------|
| Python 3.12 | Core programming language |
| Flask | Web framework for REST API |
| MongoDB Atlas | Cloud database for storing appointments |
| PyMongo | MongoDB driver for Python |
| Fernet (cryptography) | Symmetric encryption for data security |

### Frontend
| Technology | Purpose |
|------------|---------|
| HTML5 | Structure |
| CSS3 | Styling with modern flexbox/grid |
| Vanilla JavaScript | Client-side interactivity |
| Web Speech API | Browser-based voice recognition |

### APIs & Libraries
| Library | Purpose |
|---------|---------|
| gTTS | Google Text-to-Speech |
| SpeechRecognition | Voice input processing |
| deep-translator | Google Translate integration |
| FPDF | PDF report generation |
| pandas | Data manipulation |
| tabulate | Table formatting for CLI |

## 📁 Project Structure

```
Medical-Chatbot/
├── app.py                 # Flask web server & API endpoints
├── chatbot.py             # Core chatbot logic & database operations
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variables template
├── .gitignore
└── chatbot-frontend/
    ├── index.html         # Web interface
    ├── css/
    │   └── style.css      # Styling
    ├── js/
    │   └── script.js      # Frontend logic
    └── static/
        └── audio/         # TTS audio files (generated)
```

## 🚀 Getting Started

### Prerequisites
- Python 3.10 or higher
- MongoDB Atlas account (free tier works)
- Microphone (for voice features)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/Ronak-IIITD/Medical-Chatbot.git
   cd Medical-Chatbot
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   ```bash
   # Copy the example file
   cp .env.example .env
   
   # Edit .env with your credentials
   # - Add your MongoDB connection string
   # - Generate and add Fernet encryption key
   # - Set Flask secret key
   ```

5. **Run the application**
   
   For Web Interface:
   ```bash
   python app.py
   ```
   Then open `http://localhost:5000` in your browser
   
   For CLI Interface:
   ```bash
   python chatbot.py
   ```

## 💡 Usage

### As a Visitor
- Book new appointments
- Cancel existing appointments
- Reschedule appointments
- Get appointment details

### As Staff (Admin/Receptionist)
- View all appointments
- Search by name, phone, or date
- Export data (PDF, JSON, CSV)
- Delete records
- Backup appointment data

### Voice Commands
Click the microphone icon to speak your request in any supported language!

## 🔐 Security Features

- **Encrypted Storage** - All appointment data is encrypted before storing in MongoDB
- **Role-Based Access Control** - Different permissions for Admin vs Receptionist
- **Input Validation** - Phone, email, and date format validation
- **Secure Sessions** - Flask session management for web interface

## 👥 Team

Developed as a group project at IIIT Delhi.

## 📄 License

This project is for educational purposes.

---

*Built with ❤️ at IIIT Delhi*
