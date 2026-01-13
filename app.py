import os
import json
from flask import Flask, request, jsonify, session, send_from_directory
from flask_cors import CORS
# --- Add necessary imports from chatbot.py ---
from chatbot import (
    init_db, translate_text, get_exit_translations,
    reception_response, show_help, test_connection,
    # book_appointment, cancel_appointment, reschedule_appointment, # Keep original imports if needed elsewhere, but we'll use web versions
    # search_appointments, show_appointments, backup_data, delete_all_data,
    authenticate_employee, speak_text, cleanup_audio_file,
    EMPLOYEE_IDS,
    encrypt_data, decrypt_data, # Need encryption/decryption
    validate_date, validate_time, validate_phone, validate_email # Need validation
)
# --- End Add imports ---
import logging
from datetime import datetime, timedelta # Need datetime
import tempfile
from gtts import gTTS

# --- Flask App Setup ---
app = Flask(__name__, static_folder='chatbot-frontend')
app.secret_key = os.urandom(24)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30)
CORS(app)

# Configure logging for Flask app
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
app.logger.setLevel(logging.INFO)

# --- Database Initialization ---
try:
    client, collection = init_db()
    app.logger.info("Database initialized successfully.")
except Exception as e:
    app.logger.error(f"CRITICAL: Failed to initialize database on startup: {e}")
    client, collection = None, None

# --- Helper Functions for Web Context ---

def get_session_value(key, default=None):
    """Safely get a value from the session."""
    return session.get(key, default)

def set_session_value(key, value):
    """Set a value in the session."""
    session[key] = value
    session.permanent = True

def web_translate(text, target_lang_code, source_lang='en'):
    """Wrapper for translation, using session language if target not specified."""
    if not target_lang_code:
        target_lang_code = get_session_value('lang_code', 'en')
    if not text:
        return ""
    return translate_text(text, source_lang, target_lang_code)

def generate_tts_response(text, lang_code, enabled=True):
    """Generates TTS audio, saves it, and returns a URL path."""
    if not text or not enabled: # Use the 'enabled' argument
        app.logger.info(f"TTS skipped: No text or TTS disabled (enabled={enabled}).")
        return None

    try:
        audio_dir_relative = 'static/audio'
        audio_dir_absolute = os.path.join(app.static_folder, audio_dir_relative)
        os.makedirs(audio_dir_absolute, exist_ok=True)
        app.logger.info(f"Ensured audio directory exists: {audio_dir_absolute}")

        tts_lang_map = {'en': 'en', 'hi': 'hi', 'fr': 'fr', 'es': 'es', 'de': 'de'}
        tts_lang = tts_lang_map.get(lang_code, 'en')
        app.logger.info(f"Generating TTS for lang: {tts_lang}")

        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3', dir=audio_dir_absolute)
        temp_filename_absolute = temp_file.name
        temp_file.close()

        tts = gTTS(text=text, lang=tts_lang, slow=False)
        tts.save(temp_filename_absolute)
        app.logger.info(f"Generated TTS audio file: {temp_filename_absolute}")

        audio_filename = os.path.basename(temp_filename_absolute)
        audio_url = f'/{audio_dir_relative}/{audio_filename}'
        app.logger.info(f"Generated TTS URL: {audio_url}")

        return audio_url

    except Exception as e:
        app.logger.error(f"Web TTS generation error: {e}", exc_info=True)
        if 'temp_filename_absolute' in locals() and os.path.exists(temp_filename_absolute):
            try:
                os.unlink(temp_filename_absolute)
                app.logger.info(f"Cleaned up failed TTS file: {temp_filename_absolute}")
            except Exception as cleanup_e:
                app.logger.error(f"Error cleaning up failed TTS file: {cleanup_e}")
        return None

# --- Web-Specific Database Functions ---

def book_appointment_web(data, db_collection):
    """Web-friendly version to book an appointment.
       Returns (success_bool, message_or_error, appointment_data_or_None)
    """
    if db_collection is None:
        # Return False, error message, None
        return False, "Database connection is not available.", None

    # Basic validation (can be expanded)
    required_fields = ['name', 'phone', 'email', 'date', 'time', 'person']
    if not all(field in data and data[field] for field in required_fields):
        return False, "Missing required appointment details.", None
    if not validate_phone(data['phone']): return False, "Invalid phone number format (10 digits required).", None
    if not validate_email(data['email']): return False, "Invalid email format.", None
    if not validate_date(data['date']): return False, "Invalid date format (YYYY-MM-DD).", None
    if not validate_time(data['time']): return False, "Invalid time format (HH:MM).", None

    try:
        # Optional: Add check for duplicate appointments here if needed
        # ...

        appointment_data = {
            "name": data['name'],
            "phone": data['phone'],
            "email": data['email'],
            "date": data['date'],
            "time": data['time'],
            "person": data['person'],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": None # Initialize updated_at
        }
        encrypted_appointment = encrypt_data(appointment_data)
        result = db_collection.insert_one({"data": encrypted_appointment})
        if result.inserted_id:
            app.logger.info(f"Appointment booked successfully with ID: {result.inserted_id}")
            # Return True, success message with prompt, and the booked data
            success_message_en = (
                f"Appointment for {data['name']} with {data['person']} on {data['date']} at {data['time']} booked successfully! "
                "Do you want a report of this booking? (Type 'yes' or 'no')"
            )
            # Add the mongo ID string for potential future use, though not strictly needed for display
            appointment_data['_mongo_id'] = str(result.inserted_id)
            return True, success_message_en, appointment_data
        else:
            app.logger.error("Database insertion failed, no inserted_id returned.")
            return False, "Database insertion failed.", None
    except Exception as e:
        app.logger.error(f"Error in book_appointment_web: {e}", exc_info=True)
        return False, f"Booking failed due to a server error: {e}", None

def show_appointments_web(db_collection):
    """Web-friendly version to retrieve all appointments."""
    if db_collection is None:
        raise ConnectionError("Database connection is not available.")
    try:
        appointments_cursor = db_collection.find()
        decrypted_appointments = []
        count = 0
        for appointment_doc in appointments_cursor:
            count += 1
            try:
                if "data" in appointment_doc:
                    decrypted_data = decrypt_data(appointment_doc["data"])
                    if decrypted_data:
                        # Add MongoDB ID for reference if needed later (e.g., for cancel/reschedule)
                        decrypted_data['_mongo_id'] = str(appointment_doc["_id"])
                        decrypted_appointments.append(decrypted_data)
                    else:
                        # Handle case where decryption returns None (e.g., bad data)
                        app.logger.warning(f"Decryption returned None for appointment {appointment_doc.get('_id', 'N/A')}")
                        decrypted_appointments.append({"_mongo_id": str(appointment_doc.get('_id')), "error": "Decryption failed or data invalid"})
                else:
                     app.logger.warning(f"Document {appointment_doc.get('_id', 'N/A')} missing 'data' field.")
                     decrypted_appointments.append({"_mongo_id": str(appointment_doc.get('_id')), "error": "Missing 'data' field"})

            except Exception as decrypt_e:
                app.logger.error(f"Error decrypting appointment {appointment_doc.get('_id', 'N/A')} during show all: {decrypt_e}", exc_info=True)
                # Include a placeholder for corrupted data
                decrypted_appointments.append({"_mongo_id": str(appointment_doc.get('_id')), "error": f"Decryption error: {decrypt_e}"})

        app.logger.info(f"Attempted to process {count} documents. Retrieved {len(decrypted_appointments)} appointments (including potential errors).")
        return decrypted_appointments
    except Exception as e:
        app.logger.error(f"Error retrieving appointments from DB: {e}", exc_info=True)
        raise # Re-raise the exception to be caught by the caller

# --- Refactored Chatbot Functions for Web ---

def handle_web_command(user_input, lang_code, enable_tts):
    """Processes user input and returns a response dictionary."""
    response_text_en = ""
    response_text_translated = ""
    audio_url = None
    requires_auth = False
    auth_status = "pending"
    next_action = get_session_value('next_action') # Get pending action
    data_payload = None # Initialize data payload

    english_input = translate_text(user_input, lang_code, 'en').lower()
    user_input_lower = user_input.lower()

    exit_words = get_exit_translations(lang_code)
    is_exit = any(exit_word in user_input_lower for exit_word in exit_words) or "exit" in english_input

    # --- Handle Pending Actions First ---
    if next_action == 'confirm_report':
        set_session_value('next_action', None) # Consume the action
        last_appointment = get_session_value('last_booked_appointment')
        yes_translated = translate_text("yes", 'en', lang_code).lower()

        if english_input == 'yes' or user_input_lower == yes_translated:
            if last_appointment:
                response_text_en = "Okay, here is the report for your booking:"
                # Prepare payload for frontend display
                data_payload = {"appointment_report": last_appointment}
                set_session_value('last_booked_appointment', None) # Clear stored data
            else:
                response_text_en = "Sorry, I couldn't retrieve the details of the last booking."
        elif english_input == 'no' or user_input_lower == translate_text("no", 'en', lang_code).lower():
            response_text_en = "Okay, no report generated."
            set_session_value('last_booked_appointment', None) # Clear stored data
        else:
            # Re-prompt if input is not yes/no
            response_text_en = "Please type 'yes' or 'no' to confirm if you want the report."
            set_session_value('next_action', 'confirm_report') # Set action again

    # --- Handle Standard Commands and Booking Flow ---
    elif is_exit:
        response_text_en = "Session ended. You can close the tab."
        next_action = "session_end" # Use next_action for session end signal

    elif "help" in english_input:
        commands = [
            "book - Book a new appointment",
            "cancel - Cancel an existing appointment", # Keep for potential future use
            "reschedule - Change an existing appointment", # Keep for potential future use
            # Admin commands are filtered on frontend if not authenticated
            "search - Find appointments (admin/reception only)",
            "show - View all appointments (admin only)",
            "backup - Create a backup of all data (admin only)",
            "delete all - Remove all appointments (admin only)",
            "test - Test database connection",
            "help - Show this help menu",
            "exit - End the session"
        ]
        response_text_en = "Available Commands:\n" + "\n".join(commands)

    elif "book" in english_input and get_session_value('current_action') != 'booking': # Start booking only if not already booking
        set_session_value('current_action', 'booking')
        set_session_value('booking_step', 'get_name')
        response_text_en = "Okay, let's book an appointment. Please provide the visitor's name:"

    elif get_session_value('current_action') == 'booking':
        booking_step = get_session_value('booking_step')
        booking_data = get_session_value('booking_data', {})

        if booking_step == 'get_name':
            booking_data['name'] = user_input
            set_session_value('booking_step', 'get_phone')
            response_text_en = f"Got it, name is {user_input}. Now, please enter their phone number (10 digits):"
        elif booking_step == 'get_phone':
            if validate_phone(user_input):
                booking_data['phone'] = user_input
                set_session_value('booking_step', 'get_email')
                response_text_en = "Phone number saved. Please enter their email address:"
            else:
                response_text_en = "Invalid phone number. Please enter a valid 10-digit phone number."
        elif booking_step == 'get_email':
             if validate_email(user_input):
                booking_data['email'] = user_input
                set_session_value('booking_step', 'get_date')
                response_text_en = "Email saved. Please enter the appointment date (YYYY-MM-DD):"
             else:
                 response_text_en = "Invalid email format. Please enter a valid email address."
        elif booking_step == 'get_date':
            if validate_date(user_input):
                booking_data['date'] = user_input
                set_session_value('booking_step', 'get_time')
                response_text_en = "Date saved. Please enter the appointment time (HH:MM, 24-hour format):"
            else:
                response_text_en = "Invalid date format. Please enter the date in YYYY-MM-DD format."
        elif booking_step == 'get_time':
            if validate_time(user_input):
                booking_data['time'] = user_input
                set_session_value('booking_step', 'get_person')
                response_text_en = "Time saved. Whom do they want to meet?"
            else:
                response_text_en = "Invalid time format. Please enter the time in HH:MM format (e.g., 14:30)."
        elif booking_step == 'get_person':
            booking_data['person'] = user_input
            try:
                success, message_or_error, appointment_details = book_appointment_web(booking_data, collection)
                response_text_en = message_or_error

                set_session_value('current_action', None)
                set_session_value('booking_step', None)
                set_session_value('booking_data', {})

                if success:
                    set_session_value('last_booked_appointment', appointment_details)
                    set_session_value('next_action', 'confirm_report')
                else:
                    set_session_value('last_booked_appointment', None)
                    set_session_value('next_action', None)

            except Exception as e:
                app.logger.error(f"Booking process error: {e}", exc_info=True)
                response_text_en = f"❌ Sorry, there was an error booking the appointment: {e}"
                set_session_value('current_action', None)
                set_session_value('booking_step', None)
                set_session_value('booking_data', {})
                set_session_value('last_booked_appointment', None)
                set_session_value('next_action', None)

        if get_session_value('current_action') == 'booking':
             set_session_value('booking_data', booking_data)

    elif "search" in english_input or "show" in english_input or "backup" in english_input or "delete all" in english_input:
        if not get_session_value('authenticated_user'):
            response_text_en = "This command requires authentication. Please enter your Employee ID:"
            set_session_value('awaiting_auth', True)
            set_session_value('intended_action', english_input)
        else:
             response_text_en = f"Executing authenticated command: '{english_input}'..."
             if "show" in english_input:
                 try:
                     appointments = show_appointments_web(collection)
                     if appointments:
                         response_text_en = f"Retrieved {len(appointments)} appointments."
                         data_payload = {"appointments": appointments}
                     else:
                         response_text_en = "No appointments found."
                 except ConnectionError as e:
                     response_text_en = f"Database error: {e}"
                 except Exception as e:
                     app.logger.error(f"Error during 'show' command: {e}", exc_info=True)
                     response_text_en = f"An error occurred while retrieving appointments: {e}"
             else:
                 response_text_en = f"Authenticated command '{english_input}' acknowledged, but web action not fully implemented yet."

    elif get_session_value('awaiting_auth'):
        employee_id = user_input
        user_role = authenticate_employee_web(employee_id)
        if user_role:
            set_session_value('authenticated_user', user_role)
            set_session_value('awaiting_auth', False)
            response_text_en = f"Authentication successful. Welcome, {user_role}."
            auth_status = "success"
            intended_action = get_session_value('intended_action')
            if intended_action:
                response_text_en += f"\nNow processing '{intended_action}'..."
                set_session_value('intended_action', None)
                if "show" in intended_action:
                     try:
                         appointments = show_appointments_web(collection)
                         if appointments:
                             response_text_en += f" Retrieved {len(appointments)} appointments."
                             data_payload = {"appointments": appointments}
                         else:
                             response_text_en += " No appointments found."
                     except Exception as e:
                         response_text_en += f" Error retrieving appointments: {e}"
                else:
                     response_text_en += " (Web action for this command might not be fully implemented yet)."

            else:
                response_text_en += "\nYou can now use admin commands."
        else:
            response_text_en = "Authentication failed. Please enter your Employee ID or type 'cancel'."
            auth_status = "failed"

    elif user_input_lower == 'cancel' and get_session_value('awaiting_auth'):
        set_session_value('awaiting_auth', False)
        set_session_value('intended_action', None)
        response_text_en = "Authentication cancelled."
        auth_status = "cancelled"

    elif not next_action and not get_session_value('current_action') and not get_session_value('awaiting_auth'):
        response_text_en = reception_response(english_input, 'en', False)

    response_text_translated = web_translate(response_text_en, lang_code)
    audio_url = generate_tts_response(response_text_translated, lang_code, enabled=enable_tts)

    final_next_action = get_session_value('next_action')

    return {
        "response_text": response_text_translated,
        "audio_url": audio_url,
        "next_action": final_next_action,
        "auth_status": auth_status,
        "data_payload": data_payload,
        "debug_en_response": response_text_en
    }

def authenticate_employee_web(employee_id):
    """Web-friendly authentication check."""
    if employee_id in EMPLOYEE_IDS:
        return EMPLOYEE_IDS[employee_id]
    else:
        return None

# --- Flask Routes ---

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:filename>')
def serve_static_files(filename):
    if filename.endswith('.py') or filename.endswith('.db') or filename.endswith('.txt') or filename.endswith('.pdf') or filename.endswith('.json'):
        return "Access denied", 403
    return send_from_directory(app.static_folder, filename)

@app.route('/static/audio/<filename>')
def serve_audio(filename):
    audio_dir = os.path.join(app.static_folder, 'static', 'audio')
    if '..' in filename or filename.startswith('/'):
        return "Invalid filename", 400
    return send_from_directory(audio_dir, filename)

@app.route('/chat', methods=['POST'])
def chat_endpoint():
    if not request.is_json:
        return jsonify({"error": "Request must be JSON"}), 400

    data = request.get_json()
    user_message = data.get('message')
    client_lang_code = data.get('lang_code')

    if user_message == '__INIT__':
        session.clear()
        set_session_value('lang_code', client_lang_code or 'en')
        set_session_value('authenticated_user', None)
        set_session_value('awaiting_auth', False)
        set_session_value('current_action', None)
        set_session_value('booking_data', {})
        set_session_value('last_booked_appointment', None) # Initialize last booked
        set_session_value('next_action', None) # Initialize next action

        lang_code = get_session_value('lang_code')
        response_text_en = "Welcome to the IIITD Reception. Type 'help' for assistance."
        response_text_translated = web_translate(response_text_en, lang_code)
        initial_audio_url = generate_tts_response(response_text_translated, lang_code, enabled=True)
        app.logger.info(f"Initialized session for lang: {lang_code}")
        return jsonify({
            "response_text": response_text_translated,
            "audio_url": initial_audio_url,
            "lang_code": lang_code,
            "next_action": None # Ensure next_action is null on init
        })

    if not user_message:
        return jsonify({"error": "Missing 'message' in request"}), 400

    if 'lang_code' not in session: set_session_value('lang_code', client_lang_code or 'en')
    if 'authenticated_user' not in session: set_session_value('authenticated_user', None)
    if 'awaiting_auth' not in session: set_session_value('awaiting_auth', False)
    if 'current_action' not in session: set_session_value('current_action', None)
    if 'booking_data' not in session: set_session_value('booking_data', {})
    if 'last_booked_appointment' not in session: set_session_value('last_booked_appointment', None)
    if 'next_action' not in session: set_session_value('next_action', None)

    if client_lang_code and client_lang_code != session.get('lang_code'):
        set_session_value('lang_code', client_lang_code)
        app.logger.info(f"Language updated from client to: {client_lang_code}")

    lang_code = get_session_value('lang_code')
    client_enable_tts = data.get('enable_tts', True)

    app.logger.info(f"IN: '{user_message}' | Lang: {lang_code} | TTS: {client_enable_tts} | Auth: {get_session_value('authenticated_user')} | Action: {get_session_value('current_action')} | Next: {get_session_value('next_action')} | AwaitAuth: {get_session_value('awaiting_auth')}")

    response_data = handle_web_command(user_message, lang_code, client_enable_tts)

    response_data['lang_code'] = get_session_value('lang_code')

    app.logger.info(f"OUT: {response_data}")
    return jsonify(response_data)

if __name__ == '__main__':
    try:
        audio_dir_relative = 'static/audio'
        audio_dir_absolute = os.path.join(app.static_folder, audio_dir_relative)
        os.makedirs(audio_dir_absolute, exist_ok=True)
        app.logger.info(f"Static audio directory ensured at: {audio_dir_absolute}")
    except Exception as e:
        app.logger.error(f"Could not create static audio directory: {e}")

    app.run(debug=True, port=5000)
