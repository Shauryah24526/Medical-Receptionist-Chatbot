"""
Flask web application for Medical Reception Chatbot.
Refactored to use modular backend services.
"""

import os
import logging
import tempfile
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, session, send_from_directory
from flask_cors import CORS
from gtts import gTTS

# Import our new modular backend
from backend.config import Config
from backend.services.database import DatabaseService
from backend.services.encryption import EncryptionService
from backend.services.translation import TranslationService
from backend.models.appointment import AppointmentService
from backend.utils.validation import validate_appointment_data
from backend.utils.auth import AuthService

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Validate configuration
try:
    Config.validate()
except ValueError as e:
    logger.error(f"Configuration error: {e}")
    logger.error("Please create a .env file with required settings. See .env.example")
    exit(1)

# Initialize Flask app
app = Flask(__name__, static_folder="chatbot-frontend")
app.secret_key = Config.FLASK_SECRET_KEY
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)

# Configure CORS for development
# In production, replace with: CORS(app, resources={r"/api/*": {"origins": "https://yourdomain.com"}})
CORS(app)

# Initialize services
try:
    db_service = DatabaseService(
        Config.MONGODB_URI, Config.DB_NAME, Config.COLLECTION_NAME
    )
    client, collection = db_service.connect()
    logger.info("Database initialized successfully")
except Exception as e:
    logger.error(f"CRITICAL: Failed to initialize database: {e}")
    client, collection = None, None

encryption_service = EncryptionService(Config.ENCRYPTION_KEY)
translation_service = TranslationService(Config.SUPPORTED_LANGUAGES)
auth_service = AuthService(Config.get_employee_ids())

# Only create appointment service if database is available
appointment_service = None
if collection is not None:
    appointment_service = AppointmentService(collection, encryption_service)

# --- Helper Functions ---


def get_session_value(key, default=None):
    """Safely get a value from the session."""
    return session.get(key, default)


def set_session_value(key, value):
    """Set a value in the session."""
    session[key] = value
    session.permanent = True


def generate_tts_response(text, lang_code, enabled=True):
    """
    Generate TTS audio file and return URL.

    Args:
        text: Text to convert to speech
        lang_code: Language code
        enabled: Whether TTS is enabled

    Returns:
        str: URL path to audio file, or None
    """
    if not text or not enabled:
        logger.info(f"TTS skipped: No text or disabled (enabled={enabled})")
        return None

    try:
        audio_dir_relative = "static/audio"
        audio_dir_absolute = os.path.join(app.static_folder, audio_dir_relative)
        os.makedirs(audio_dir_absolute, exist_ok=True)

        tts_lang_map = {"en": "en", "hi": "hi", "fr": "fr", "es": "es", "de": "de"}
        tts_lang = tts_lang_map.get(lang_code, "en")

        temp_file = tempfile.NamedTemporaryFile(
            delete=False, suffix=".mp3", dir=audio_dir_absolute
        )
        temp_filename_absolute = temp_file.name
        temp_file.close()

        tts = gTTS(text=text, lang=tts_lang, slow=False)
        tts.save(temp_filename_absolute)
        logger.info(f"Generated TTS audio: {temp_filename_absolute}")

        audio_filename = os.path.basename(temp_filename_absolute)
        audio_url = f"/{audio_dir_relative}/{audio_filename}"

        return audio_url

    except Exception as e:
        logger.error(f"TTS generation error: {e}", exc_info=True)
        if "temp_filename_absolute" in locals() and os.path.exists(
            temp_filename_absolute
        ):
            try:
                os.unlink(temp_filename_absolute)
            except Exception:
                pass
        return None


def handle_web_command(user_input, lang_code, enable_tts):
    """
    Process user input and return response.

    Args:
        user_input: User's message
        lang_code: Current language code
        enable_tts: Whether TTS is enabled

    Returns:
        dict: Response data including text, audio, and any data payload
    """
    response_text_en = ""
    audio_url = None
    next_action = get_session_value("next_action")
    data_payload = None
    auth_status = "pending"

    # Translate input to English for processing
    english_input = translation_service.translate(user_input, lang_code, "en").lower()
    user_input_lower = user_input.lower()

    # Check for exit command
    exit_words = translation_service.get_exit_words(lang_code)
    is_exit = (
        any(word in user_input_lower for word in exit_words) or "exit" in english_input
    )

    # --- Handle different commands ---

    if next_action == "confirm_report":
        # User is confirming if they want a report
        set_session_value("next_action", None)
        last_appointment = get_session_value("last_booked_appointment")

        if (
            english_input == "yes"
            or user_input_lower
            == translation_service.translate("yes", "en", lang_code).lower()
        ):
            if last_appointment:
                response_text_en = "Here is your booking confirmation:"
                data_payload = {"appointment_report": last_appointment}
                set_session_value("last_booked_appointment", None)
            else:
                response_text_en = "Sorry, I couldn't retrieve the booking details."
        elif english_input == "no":
            response_text_en = "Okay, no report generated."
            set_session_value("last_booked_appointment", None)
        else:
            response_text_en = (
                "Please type 'yes' or 'no' to confirm if you want the report."
            )
            set_session_value("next_action", "confirm_report")

    elif is_exit:
        response_text_en = (
            "Session ended. You can close the tab or refresh to start a new session."
        )
        next_action = "session_end"

    elif "help" in english_input:
        commands = [
            "book - Book a new appointment",
            "cancel - Cancel an existing appointment",
            "reschedule - Change an existing appointment",
            "search - Find appointments (requires authentication)",
            "show - View all appointments (requires authentication)",
            "backup - Create backup of all data (requires authentication)",
            "delete all - Remove all appointments (requires authentication)",
            "test - Test database connection",
            "help - Show this help menu",
            "exit - End the session",
        ]
        response_text_en = "Available Commands:\n" + "\n".join(commands)

    elif "book" in english_input and get_session_value("current_action") != "booking":
        # Start booking process
        set_session_value("current_action", "booking")
        set_session_value("booking_step", "get_name")
        response_text_en = (
            "Let's book an appointment. Please provide the visitor's name:"
        )

    elif get_session_value("current_action") == "booking":
        # Handle booking flow
        response_text_en = handle_booking_flow(user_input, appointment_service)
        if response_text_en.startswith("Appointment for"):
            set_session_value("next_action", "confirm_report")

    elif (
        "search" in english_input
        or "show" in english_input
        or "backup" in english_input
        or "delete all" in english_input
    ):
        # Commands requiring authentication
        if not get_session_value("authenticated_user"):
            response_text_en = (
                "This command requires authentication. Please enter your Employee ID:"
            )
            set_session_value("awaiting_auth", True)
            set_session_value("intended_action", english_input)
        else:
            if "show" in english_input and appointment_service:
                appointments = appointment_service.get_all_appointments()
                if appointments:
                    response_text_en = f"Retrieved {len(appointments)} appointments."
                    data_payload = {"appointments": appointments}
                else:
                    response_text_en = "No appointments found."
            else:
                response_text_en = f"Command '{english_input}' acknowledged (implementation in progress)."

    elif get_session_value("awaiting_auth"):
        # Handle authentication
        employee_id = user_input
        user_role = auth_service.authenticate(employee_id)

        if user_role:
            set_session_value("authenticated_user", user_role)
            set_session_value("awaiting_auth", False)
            response_text_en = f"Authentication successful. Welcome, {user_role}."
            auth_status = "success"

            # Execute intended action
            intended_action = get_session_value("intended_action")
            if intended_action and "show" in intended_action and appointment_service:
                appointments = appointment_service.get_all_appointments()
                if appointments:
                    response_text_en += f" Retrieved {len(appointments)} appointments."
                    data_payload = {"appointments": appointments}
            set_session_value("intended_action", None)
        else:
            response_text_en = "Authentication failed. Please enter a valid Employee ID or type 'cancel'."
            auth_status = "failed"

    elif user_input_lower == "cancel" and get_session_value("awaiting_auth"):
        set_session_value("awaiting_auth", False)
        set_session_value("intended_action", None)
        response_text_en = "Authentication cancelled."
        auth_status = "cancelled"

    else:
        # Default response
        response_text_en = (
            "I'm here to help with appointments. Type 'help' to see available commands."
        )

    # Translate response and generate TTS
    response_text_translated = translation_service.translate(
        response_text_en, "en", lang_code
    )
    audio_url = generate_tts_response(
        response_text_translated, lang_code, enabled=enable_tts
    )

    return {
        "response_text": response_text_translated,
        "audio_url": audio_url,
        "next_action": get_session_value("next_action"),
        "auth_status": auth_status,
        "data_payload": data_payload,
        "debug_en_response": response_text_en,
    }


def handle_booking_flow(user_input, appt_service):
    """Handle the multi-step booking process."""
    booking_step = get_session_value("booking_step")
    booking_data = get_session_value("booking_data", {})

    if booking_step == "get_name":
        booking_data["name"] = user_input
        set_session_value("booking_step", "get_phone")
        set_session_value("booking_data", booking_data)
        return (
            f"Got it, name is {user_input}. Please enter the phone number (10 digits):"
        )

    elif booking_step == "get_phone":
        from backend.utils.validation import validate_phone

        if validate_phone(user_input):
            booking_data["phone"] = user_input
            set_session_value("booking_step", "get_email")
            set_session_value("booking_data", booking_data)
            return "Phone number saved. Please enter the email address:"
        return "Invalid phone number. Please enter a valid 10-digit phone number."

    elif booking_step == "get_email":
        from backend.utils.validation import validate_email

        if validate_email(user_input):
            booking_data["email"] = user_input
            set_session_value("booking_step", "get_date")
            set_session_value("booking_data", booking_data)
            return "Email saved. Please enter the appointment date (YYYY-MM-DD):"
        return "Invalid email format. Please enter a valid email address."

    elif booking_step == "get_date":
        from backend.utils.validation import validate_date

        if validate_date(user_input):
            booking_data["date"] = user_input
            set_session_value("booking_step", "get_time")
            set_session_value("booking_data", booking_data)
            return (
                "Date saved. Please enter the appointment time (HH:MM, 24-hour format):"
            )
        return "Invalid date format. Please enter the date in YYYY-MM-DD format."

    elif booking_step == "get_time":
        from backend.utils.validation import validate_time

        if validate_time(user_input):
            booking_data["time"] = user_input
            set_session_value("booking_step", "get_person")
            set_session_value("booking_data", booking_data)
            return "Time saved. Who will the visitor meet?"
        return "Invalid time format. Please enter time in HH:MM format (e.g., 14:30)."

    elif booking_step == "get_person":
        booking_data["person"] = user_input

        if not appt_service:
            return "Database unavailable. Cannot complete booking."

        # Validate all data
        is_valid, error_msg = validate_appointment_data(booking_data)
        if not is_valid:
            return f"Booking failed: {error_msg}"

        # Check for conflicts
        if appt_service.check_conflict(
            booking_data["date"], booking_data["time"], booking_data["person"]
        ):
            return f"Warning: There is already an appointment with {booking_data['person']} at {booking_data['time']} on {booking_data['date']}. Please choose a different time."

        # Create appointment
        success, message, appointment_details = appt_service.create_appointment(
            booking_data
        )

        # Reset booking state
        set_session_value("current_action", None)
        set_session_value("booking_step", None)
        set_session_value("booking_data", {})

        if success:
            set_session_value("last_booked_appointment", appointment_details)
            return (
                message + " Do you want a report of this booking? (Type 'yes' or 'no')"
            )
        else:
            return message

    return "Booking process error. Please start over by typing 'book'."


# --- Flask Routes ---


@app.route("/")
def index():
    """Serve the main HTML page."""
    return send_from_directory(app.static_folder, "index.html")


@app.route("/<path:filename>")
def serve_static_files(filename):
    """Serve static files with security checks."""
    # Block access to sensitive files
    if filename.endswith((".py", ".db", ".txt", ".pdf", ".json", ".env")):
        return "Access denied", 403
    return send_from_directory(app.static_folder, filename)


@app.route("/static/audio/<filename>")
def serve_audio(filename):
    """Serve generated audio files."""
    audio_dir = os.path.join(app.static_folder, "static", "audio")
    # Security check: prevent directory traversal
    if ".." in filename or filename.startswith("/"):
        return "Invalid filename", 400
    return send_from_directory(audio_dir, filename)


@app.route("/chat", methods=["POST"])
def chat_endpoint():
    """Main chat endpoint for processing messages."""
    if not request.is_json:
        return jsonify({"error": "Request must be JSON"}), 400

    data = request.get_json()
    user_message = data.get("message")
    client_lang_code = data.get("lang_code")

    # Handle session initialization
    if user_message == "__INIT__":
        session.clear()
        set_session_value("lang_code", client_lang_code or "en")
        set_session_value("authenticated_user", None)
        set_session_value("awaiting_auth", False)
        set_session_value("current_action", None)
        set_session_value("booking_data", {})
        set_session_value("last_booked_appointment", None)
        set_session_value("next_action", None)

        lang_code = get_session_value("lang_code")
        response_text_en = (
            "Welcome to IIIT Delhi Reception. Type 'help' for assistance."
        )
        response_text_translated = translation_service.translate(
            response_text_en, "en", lang_code
        )
        initial_audio_url = generate_tts_response(
            response_text_translated, lang_code, enabled=True
        )

        logger.info(f"Session initialized for language: {lang_code}")
        return jsonify(
            {
                "response_text": response_text_translated,
                "audio_url": initial_audio_url,
                "lang_code": lang_code,
                "next_action": None,
            }
        )

    if not user_message:
        return jsonify({"error": "Missing 'message' in request"}), 400

    # Initialize session values if not present
    if "lang_code" not in session:
        set_session_value("lang_code", client_lang_code or "en")
    if "authenticated_user" not in session:
        set_session_value("authenticated_user", None)
    if "awaiting_auth" not in session:
        set_session_value("awaiting_auth", False)
    if "current_action" not in session:
        set_session_value("current_action", None)
    if "booking_data" not in session:
        set_session_value("booking_data", {})
    if "last_booked_appointment" not in session:
        set_session_value("last_booked_appointment", None)
    if "next_action" not in session:
        set_session_value("next_action", None)

    # Update language if changed
    if client_lang_code and client_lang_code != session.get("lang_code"):
        set_session_value("lang_code", client_lang_code)

    lang_code = get_session_value("lang_code")
    client_enable_tts = data.get("enable_tts", True)

    logger.info(
        f"Processing: '{user_message}' | Lang: {lang_code} | TTS: {client_enable_tts}"
    )

    # Process command and generate response
    response_data = handle_web_command(user_message, lang_code, client_enable_tts)
    response_data["lang_code"] = get_session_value("lang_code")

    logger.info(f"Response: {response_data.get('response_text', '')[:50]}...")
    return jsonify(response_data)


if __name__ == "__main__":
    try:
        # Ensure audio directory exists
        audio_dir_relative = "static/audio"
        audio_dir_absolute = os.path.join(app.static_folder, audio_dir_relative)
        os.makedirs(audio_dir_absolute, exist_ok=True)
        logger.info(f"Audio directory ready: {audio_dir_absolute}")
    except Exception as e:
        logger.error(f"Could not create audio directory: {e}")

    logger.info(f"Starting server on {Config.FLASK_HOST}:{Config.FLASK_PORT}")
    app.run(debug=Config.FLASK_DEBUG, host=Config.FLASK_HOST, port=Config.FLASK_PORT)
