import json
import os
import re
from datetime import datetime
from fpdf import FPDF
from pymongo import MongoClient
from pymongo.errors import OperationFailure, ConnectionFailure
from cryptography.fernet import Fernet
import logging
import tabulate
import pandas as pd
import speech_recognition as sr
from deep_translator import GoogleTranslator
from gtts import gTTS
import tempfile
import time
import threading
from bson.objectid import ObjectId # Import ObjectId

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Hardcoded Employee IDs with extended functionality
EMPLOYEE_IDS = {
    "admin123": "Admin",
    "reception2025": "Receptionist"
}

# Encryption Key
ENCRYPTION_KEY = b'QuH7hfkoyXKJKCM7BxGSmQpgseNJwGiSq5Lgvx3hfpo='
cipher = Fernet(ENCRYPTION_KEY)

# Database configuration
CONNECTION_STRING = "mongodb+srv://zenintoji8875:DehVbZhwhVgf4PGy@cluster0.ljs7xch.mongodb.net/reception_db?retryWrites=true&w=majority&appName=Cluster0"
DB_NAME = "reception_db"
COLLECTION_NAME = "appointments"

# Global variable to hold temporary audio file paths for cleanup
temp_audio_files = []

# Global variable for TTS state
enable_tts = False

# MongoDB Connection Setup with detailed error handling
def init_db():
    try:
        logging.info("Attempting to connect to MongoDB...")
        client = MongoClient(CONNECTION_STRING, serverSelectionTimeoutMS=5000)
        client.admin.command('ping')  # Verify connection is alive
        logging.info("Connected to MongoDB successfully!")
        db = client[DB_NAME]
        collection = db[COLLECTION_NAME]
        # Test if we can write to the database
        test_doc = {"test": "connection"}
        collection.insert_one(test_doc)
        collection.delete_one({"_id": test_doc["_id"]})
        return client, collection
    except ConnectionFailure as e:
        logging.error(f"MongoDB connection error: {str(e)}")
        print(f"⚠️ Database connection failed: {str(e)}")
        print("Please check your internet connection and MongoDB Atlas status.")
        raise
    except OperationFailure as e:
        logging.error(f"MongoDB authentication error: {str(e)}")
        print(f"⚠️ Database authentication failed: {str(e)}")
        print("Please check your MongoDB username and password.")
        raise
    except Exception as e:
        logging.error(f"Unexpected database error: {str(e)}")
        print(f"⚠️ Database error: {str(e)}")
        raise

# Encrypt data
def encrypt_data(data):
    json_data = json.dumps(data)
    encrypted_data = cipher.encrypt(json_data.encode())
    return encrypted_data

# Decrypt data
def decrypt_data(encrypted_data):
    try:
        decrypted_data = cipher.decrypt(encrypted_data).decode()
        return json.loads(decrypted_data)
    except Exception as e:
        logging.error(f"Error decrypting data: {str(e)}")
        return None

# Validation Functions
def validate_date(date_str):
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False

def validate_phone(phone_str):
    return re.fullmatch(r"\d{10}", phone_str) is not None

def validate_time(time_str):
    return re.fullmatch(r"[0-2][0-9]:[0-5][0-9]", time_str) is not None

def validate_email(email_str):
    return re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email_str) is not None

# --- Text-to-Speech (gTTS) Implementation ---

# Function to clean up temporary audio files
def cleanup_audio_file(filename):
    """Deletes the specified temporary audio file."""
    try:
        if filename and os.path.exists(filename):
            time.sleep(2) # Give some time for playback to finish
            os.unlink(filename)
            logging.info(f"Cleaned up temporary audio file: {filename}")
            if filename in temp_audio_files:
                temp_audio_files.remove(filename)
    except Exception as e:
        logging.error(f"Error cleaning up audio file {filename}: {str(e)}")

# Text-to-Speech function with multilingual support using gTTS
def speak_text(text, lang_code='en'):
    """Converts text to speech using gTTS and plays it."""
    global enable_tts
    if not text or not enable_tts: # Check global flag
        return None
    try:
        # Map language codes to gTTS compatible codes if needed
        tts_lang_map = {
            'en': 'en',
            'hi': 'hi',
            'fr': 'fr',
            'es': 'es',
            'de': 'de'
        }
        tts_lang = tts_lang_map.get(lang_code, 'en') # Default to English

        # Create a temporary file for the audio
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
        temp_filename = temp_file.name
        temp_file.close() # Close the file handle so gTTS can write to it

        # Create gTTS object and save to file
        tts = gTTS(text=text, lang=tts_lang, slow=False)
        tts.save(temp_filename)
        logging.info(f"Generated TTS audio file: {temp_filename}")

        # Play the audio using OS-specific commands
        if os.name == 'nt':  # Windows
            os.system(f'cmd /c start "" "{temp_filename}"')
        elif os.name == 'posix':  # macOS and Linux
            if os.uname().sysname == 'Darwin':  # macOS
                os.system(f'afplay "{temp_filename}"')
            else:  # Linux (requires mpg123 or similar player installed)
                if os.system('which mpg123 > /dev/null') == 0:
                    os.system(f'mpg123 "{temp_filename}"')
                elif os.system('which play > /dev/null') == 0: # SoX player
                    os.system(f'play "{temp_filename}"')
                else:
                    print("⚠️ Could not find a suitable audio player (mpg123 or play). Please install one.")
                    cleanup_audio_file(temp_filename) # Clean up if can't play
                    return None
        else:
            print(f"⚠️ Unsupported OS for audio playback: {os.name}")
            cleanup_audio_file(temp_filename) # Clean up if can't play
            return None

        # Add file to list for potential cleanup later and schedule cleanup
        temp_audio_files.append(temp_filename)
        threading.Timer(15.0, cleanup_audio_file, [temp_filename]).start() # Cleanup after 15 seconds

        return temp_filename # Return filename in case immediate action is needed

    except Exception as e:
        logging.error(f"Text-to-speech error: {str(e)}")
        print(f"❌ Text-to-speech failed: {str(e)}")
        # Attempt cleanup if file was created
        if 'temp_filename' in locals() and os.path.exists(temp_filename):
            cleanup_audio_file(temp_filename)
        return None

# --- End of Text-to-Speech Implementation ---

# Translation function (no speech)
def translate_text(text, source_lang='auto', target_lang='en'):
    """Translates text without speaking."""
    try:
        if not text or text.strip() == "":
            return ""
        translator = GoogleTranslator(source=source_lang, target=target_lang)
        return translator.translate(text)
    except Exception as e:
        logging.error(f"Translation error: {str(e)}")
        return text # Return original text if translation fails

# Modified translate text with speech option
def translate_text_with_speech(text, source_lang='auto', target_lang='en', speak=True):
    """Translates text and optionally speaks it."""
    translated_text = translate_text(text, source_lang, target_lang)
    if speak and translated_text:
        speak_text(translated_text, target_lang) # speak_text checks enable_tts flag
    return translated_text

def get_language_choice():
    print("\n" + "="*50)
    print("  Welcome to IIIT Delhi Reception Management System")
    print("="*50)
    print("Please select your preferred language:")
    print("1. English (en)")
    print("2. Hindi (hi)")
    print("3. French (fr)")
    print("4. Spanish (es)")
    print("5. German (de)")

    while True:
        try:
            choice = int(input("Enter your choice (1-5): "))
            if 1 <= choice <= 5:
                languages = {
                    1: ("en", "English"),
                    2: ("hi", "Hindi"),
                    3: ("fr", "French"),
                    4: ("es", "Spanish"),
                    5: ("de", "German")
                }
                return languages[choice]
            else:
                print("Please enter a number between 1 and 5.")
        except ValueError:
            print("Please enter a valid number.")

def get_exit_translations(lang_code):
    exit_words = {
        'en': ['exit', 'quit'],
        'hi': ['बाहर निकलें', 'छोड़ें'],
        'fr': ['sortir', 'quitter'],
        'es': ['salir', 'salida'],
        'de': ['verlassen', 'beenden'] # Added German
    }
    # Also include the English words for robustness
    base_exit = ['exit', 'quit']
    translated_exit = exit_words.get(lang_code, [])
    return list(set(base_exit + translated_exit)) # Combine and remove duplicates

# Voice input function
def get_voice_input(lang_code='en'):
    recognizer = sr.Recognizer()
    # Map our lang codes to speech_recognition codes
    sr_lang_map = {
        'en': 'en-US',
        'hi': 'hi-IN',
        'fr': 'fr-FR',
        'es': 'es-ES',
        'de': 'de-DE'
    }
    sr_lang = sr_lang_map.get(lang_code, 'en-US')

    try:
        listen_msg = translate_text("Listening... Speak now", 'en', lang_code)
        print(listen_msg)
        speak_text(listen_msg, lang_code) # Speak "Listening..."

        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10) # Added phrase time limit

        processing_msg = translate_text("Processing your speech...", 'en', lang_code)
        print(processing_msg)

        # Recognize speech using Google's speech recognition
        text = recognizer.recognize_google(audio, language=sr_lang)

        said_msg = translate_text('You said:', 'en', lang_code)
        print(f"{said_msg} {text}")
        return text

    except sr.WaitTimeoutError:
        timeout_msg = translate_text("No speech detected within the time limit. Please try again.", 'en', lang_code)
        print(timeout_msg)
        speak_text(timeout_msg, lang_code) # Speak error
    except sr.UnknownValueError:
        unknown_msg = translate_text("Could not understand your speech. Please try again.", 'en', lang_code)
        print(unknown_msg)
        speak_text(unknown_msg, lang_code) # Speak error
    except sr.RequestError as e:
        request_err_msg = translate_text(f"Could not request results from speech recognition service; {str(e)}", 'en', lang_code)
        print(request_err_msg)
        speak_text(request_err_msg, lang_code) # Speak error
    except Exception as e:
        general_err_msg = translate_text(f"An unexpected error occurred during voice input: {str(e)}", 'en', lang_code)
        print(general_err_msg)
        logging.error(f"Voice input error: {str(e)}")

    return None

# Admin authentication with multilingual support
def authenticate_employee(lang_code='en', enable_tts=False): # Pass enable_tts flag
    attempts = 3
    auth_msg = translate_text("Please enter your Employee ID: ", 'en', lang_code)

    while attempts > 0:
        print(auth_msg, end="") # Print without newline
        speak_text(auth_msg, lang_code) # Speak prompt
        employee_id = input() # Get input on the same line

        if employee_id in EMPLOYEE_IDS:
            success_msg = translate_text(f"Authentication successful. Welcome, {EMPLOYEE_IDS[employee_id]}.", 'en', lang_code)
            print(success_msg)
            speak_text(success_msg, lang_code) # Speak success
            return employee_id
        else:
            attempts -= 1
            denied_msg = translate_text(f"Access Denied. {attempts} attempts remaining.", 'en', lang_code)
            print(denied_msg)
            speak_text(denied_msg, lang_code) # Speak denial

    fail_msg = translate_text("Authentication failed. Access denied.", 'en', lang_code)
    print(fail_msg)
    speak_text(fail_msg, lang_code) # Speak failure
    return None

# Display data in a tabular format (MODIFIED to handle S.No)
def display_table(data_list):
    if not data_list:
        print("No data to display.")
        return None # Return None if no data

    try:
        # Check if S.No is already added to the data
        has_sno = all('S.No' in item for item in data_list)

        # Add serial numbers to the data if not already present
        if not has_sno:
            for i, item in enumerate(data_list, 1):
                item['S.No'] = i

        # Ensure consistent column order with S.No first
        headers = ["S.No", "name", "phone", "email", "date", "time", "person", "created_at", "updated_at"]
        display_data = []

        for item in data_list:
            row = {h: item.get(h, '') for h in headers if h in item}
            # Include MongoDB ID for reference but don't display it
            if '_mongo_id' in item:
                row['_mongo_id'] = item['_mongo_id']
            display_data.append(row)

        if not display_data:
             print("No data with standard headers found.")
             return None # Return None if no displayable data

        df = pd.DataFrame(display_data)
        # Use only columns that actually have data
        df = df.dropna(axis=1, how='all')
        # Drop the _mongo_id column from display (but keep it in the data)
        if '_mongo_id' in df.columns:
            df_display = df.drop('_mongo_id', axis=1)
        else:
            df_display = df

        table_headers = df_display.columns.tolist()
        table = tabulate.tabulate(df_display, headers=table_headers, tablefmt="grid", showindex=False)
        print(table)
        return display_data  # Return the data with S.No and _mongo_id for further operations
    except ImportError:
        print("⚠️ Libraries 'pandas' or 'tabulate' not found. Displaying raw data.")
        display_data_raw = []
        for i, data in enumerate(data_list, 1):
            print(f"\n--- Record {i} ---")
            if 'S.No' not in data:
                print(f"S.No: {i}")
                data['S.No'] = i
            display_data_raw.append(data.copy()) # Add copy to list
            for key, value in data.items():
                if key != '_mongo_id':  # Don't show mongo ID in raw display
                    print(f"{key}: {value}")
        return display_data_raw # Return raw data list
    except Exception as e:
        print(f"Error displaying table: {e}")
        logging.error(f"Table display error: {e}")
        return None


# Backup all data to a JSON file
def backup_data(lang_code='en', enable_tts=False): # Pass enable_tts flag
    header_msg = translate_text("\nBackup Data", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    employee_id = authenticate_employee(lang_code, enable_tts) # Pass flag
    if employee_id:
        try:
            progress_msg = translate_text("Creating backup...", 'en', lang_code)
            print(progress_msg)
            speak_text(progress_msg, lang_code) # Speak progress

            appointments = list(collection.find())
            backup = []

            for appointment in appointments:
                try:
                    if "data" in appointment:
                        decrypted_data = decrypt_data(appointment["data"])
                        if decrypted_data:
                            # Add the MongoDB ID for reference if needed
                            decrypted_data['_id'] = str(appointment["_id"])
                            backup.append(decrypted_data)
                except Exception as e:
                    logging.error(f"Error processing appointment during backup: {str(e)}")

            if not backup:
                no_data_msg = translate_text("No data found to backup.", 'en', lang_code)
                print(no_data_msg)
                speak_text(no_data_msg, lang_code) # Speak info
                return False

            backup_file = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(backup_file, "w", encoding='utf-8') as f:
                json.dump(backup, f, indent=4, ensure_ascii=False) # Ensure correct encoding for non-ASCII chars

            success_msg = translate_text(f"✅ Backup completed successfully. Data saved to '{backup_file}'.", 'en', lang_code)
            print(success_msg)
            speak_text(success_msg, lang_code) # Speak success
            return True
        except Exception as e:
            logging.error(f"Backup failed: {str(e)}")
            error_msg = translate_text(f"❌ Backup failed: {str(e)}", 'en', lang_code)
            print(error_msg)
            speak_text(error_msg, lang_code) # Speak error
            return False
    return False

# Search for appointments with multilingual support
def search_appointments(lang_code='en', enable_tts=False): # Pass enable_tts flag
    header_msg = translate_text("\nSearch Appointments", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    # Add authentication requirement
    employee_id = authenticate_employee(lang_code, enable_tts) # Pass flag
    if not employee_id:
        # Auth message already printed and spoken in authenticate_employee
        return

    search_prompt = translate_text("Enter a name, phone number, or date (YYYY-MM-DD) to search: ", 'en', lang_code)
    print(search_prompt, end="")
    speak_text(search_prompt, lang_code) # Speak prompt
    query = input().strip().lower()
    results = []

    if not query:
        empty_query_msg = translate_text("Search query cannot be empty.", 'en', lang_code)
        print(empty_query_msg)
        speak_text(empty_query_msg, lang_code) # Speak error
        return

    try:
        searching_msg = translate_text("Searching...", 'en', lang_code)
        print(searching_msg)
        speak_text(searching_msg, lang_code) # Speak progress

        appointments = list(collection.find())
        for appointment in appointments:
            try:
                if "data" in appointment:
                    decrypted_data = decrypt_data(appointment["data"])
                    if decrypted_data:
                        # Check against multiple fields
                        match = False
                        if query in decrypted_data.get("name", "").lower(): match = True
                        if query in decrypted_data.get("phone", ""): match = True
                        if query == decrypted_data.get("date", ""): match = True # Exact date match

                        if match:
                            results.append(decrypted_data)
            except Exception as e:
                logging.error(f"Error decrypting appointment during search: {str(e)}")

        if results:
            found_msg = translate_text(f"\nFound {len(results)} matching appointment(s):", 'en', lang_code)
            print(found_msg)
            speak_text(found_msg, lang_code) # Speak result count

            display_table(results) # Display table with S.No
        else:
            not_found_msg = translate_text("No matching appointments found.", 'en', lang_code)
            print(not_found_msg)
            speak_text(not_found_msg, lang_code) # Speak info
    except Exception as e:
        logging.error(f"Search error: {str(e)}")
        error_msg = translate_text(f"❌ Search failed: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error

# Book an appointment with multilingual support
def book_appointment(lang_code='en', enable_tts=False, details=None): # Pass enable_tts flag
    header_msg = translate_text("\nBook New Appointment", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    if details:
        # If details are passed (e.g., from voice command parsing later)
        name, phone, email, date, time_input, person = details['name'], details['phone'], details['email'], details['date'], details['time'], details['person']
    else:
        # Get details via input prompts
        name_msg = translate_text("Please provide your name: ", 'en', lang_code)
        print(name_msg, end="")
        speak_text(name_msg, lang_code) # Speak prompt
        name = input()

        phone_msg = translate_text("Enter your phone number (10 digits): ", 'en', lang_code)
        while True:
            print(phone_msg, end="")
            speak_text(phone_msg, lang_code) # Speak prompt
            phone = input()
            if validate_phone(phone):
                break
            phone_error = translate_text("Invalid phone number. Please enter a valid 10-digit phone number.", 'en', lang_code)
            print(phone_error)
            speak_text(phone_error, lang_code) # Speak error

        email_msg = translate_text("Enter your email ID: ", 'en', lang_code)
        while True:
            print(email_msg, end="")
            speak_text(email_msg, lang_code) # Speak prompt
            email = input()
            if validate_email(email):
                break
            email_error = translate_text("Invalid email format. Please enter a valid email address.", 'en', lang_code)
            print(email_error)
            speak_text(email_error, lang_code) # Speak error

        date_msg = translate_text("Enter the date (YYYY-MM-DD): ", 'en', lang_code)
        while True:
            print(date_msg, end="")
            speak_text(date_msg, lang_code) # Speak prompt
            date = input()
            if validate_date(date):
                break
            date_error = translate_text("Invalid date format. Please enter the date in YYYY-MM-DD format.", 'en', lang_code)
            print(date_error)
            speak_text(date_error, lang_code) # Speak error

        time_msg = translate_text("Enter the time (HH:MM, 24-hour format): ", 'en', lang_code)
        while True:
            print(time_msg, end="")
            speak_text(time_msg, lang_code) # Speak prompt
            time_input = input()
            if validate_time(time_input):
                break
            time_error = translate_text("Invalid time format. Please enter the time in HH:MM format (e.g., 14:30).", 'en', lang_code)
            print(time_error)
            speak_text(time_error, lang_code) # Speak error

        person_msg = translate_text("Whom do you want to meet?: ", 'en', lang_code)
        print(person_msg, end="")
        speak_text(person_msg, lang_code) # Speak prompt
        person = input()

    try:
        # Check for duplicate appointments (same person, date, time)
        checking_msg = translate_text("Checking for existing appointments...", 'en', lang_code)
        print(checking_msg)

        appointments = list(collection.find())
        for appointment_doc in appointments:
            try:
                decrypted_data = decrypt_data(appointment_doc["data"])
                if decrypted_data and (
                    decrypted_data.get("date", "") == date and
                    decrypted_data.get("time", "") == time_input and
                    decrypted_data.get("person", "").lower() == person.lower()):
                    # Found a potential conflict at the same time slot
                    conflict_msg = translate_text(f"⚠️ Warning: There is already an appointment scheduled with {person} at {time_input} on {date}. Please choose a different time or check the details.", 'en', lang_code)
                    print(conflict_msg)
                    speak_text(conflict_msg, lang_code) # Speak warning
                    return # Stop booking process
            except Exception as e:
                logging.error(f"Error decrypting data during booking check: {str(e)}")

        # Proceed with booking if no conflict found
        appointment_data = {
            "name": name,
            "phone": phone,
            "email": email,
            "date": date,
            "time": time_input,
            "person": person,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": None # Initialize updated_at
        }
        booking_msg = translate_text("Booking appointment...", 'en', lang_code)
        print(booking_msg)

        encrypted_appointment = encrypt_data(appointment_data)
        collection.insert_one({"data": encrypted_appointment})

        success_msg = translate_text(f"✅ Your appointment with {person} on {date} at {time_input} has been booked successfully!", 'en', lang_code)
        print(success_msg)
        speak_text(success_msg, lang_code) # Speak success

        # Generate confirmation details
        confirm_header = translate_text("\nAppointment Details:", 'en', lang_code)
        print(confirm_header)
        print(translate_text(f"Name: {name}", 'en', lang_code))
        print(translate_text(f"Phone: {phone}", 'en', lang_code))
        print(translate_text(f"Email: {email}", 'en', lang_code))
        print(translate_text(f"Date: {date}", 'en', lang_code))
        print(translate_text(f"Time: {time_input}", 'en', lang_code))
        print(translate_text(f"Meeting with: {person}", 'en', lang_code))

    except Exception as e:
        logging.error(f"Booking error: {str(e)}")
        error_msg = translate_text(f"❌ Booking failed: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error


# Cancel an appointment with multilingual support
def cancel_appointment(lang_code='en', enable_tts=False): # Pass enable_tts flag
    header_msg = translate_text("\nCancel Appointment", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    name_msg = translate_text("Please provide your name: ", 'en', lang_code)
    print(name_msg, end="")
    speak_text(name_msg, lang_code) # Speak prompt
    name = input()

    phone_msg = translate_text("Enter your phone number (10 digits): ", 'en', lang_code)
    while True:
        print(phone_msg, end="")
        speak_text(phone_msg, lang_code) # Speak prompt
        phone = input()
        if validate_phone(phone):
            break
        phone_error = translate_text("Invalid phone number. Please enter a valid 10-digit phone number.", 'en', lang_code)
        print(phone_error)
        speak_text(phone_error, lang_code) # Speak error

    date_msg = translate_text("Enter the date of the appointment (YYYY-MM-DD) or press Enter to search all for this name/phone: ", 'en', lang_code)
    print(date_msg, end="")
    speak_text(date_msg, lang_code) # Speak prompt
    date_input = input()
    if date_input and not validate_date(date_input):
        date_error = translate_text("Invalid date format. Searching all appointments for this name/phone.", 'en', lang_code)
        print(date_error)
        speak_text(date_error, lang_code) # Speak error
        date_input = "" # Reset to search all if format is wrong

    try:
        searching_msg = translate_text("Searching for appointments to cancel...", 'en', lang_code)
        print(searching_msg)

        appointments = list(collection.find())
        matches = []

        for appointment_doc in appointments:
            try:
                decrypted_data = decrypt_data(appointment_doc["data"])
                if decrypted_data:
                    name_match = decrypted_data.get("name", "").lower() == name.lower()
                    phone_match = decrypted_data.get("phone", "") == phone
                    date_match = (not date_input or date_input == decrypted_data.get("date", ""))

                    if name_match and phone_match and date_match:
                        matches.append((appointment_doc["_id"], decrypted_data))
            except Exception as e:
                logging.error(f"Error decrypting data during cancellation search: {str(e)}")

        if not matches:
            not_found_msg = translate_text("No matching appointments found to cancel.", 'en', lang_code)
            print(not_found_msg)
            speak_text(not_found_msg, lang_code) # Speak info
            return

        appointment_to_cancel_id = None
        if len(matches) > 1:
            found_msg = translate_text(f"\nFound {len(matches)} matching appointments:", 'en', lang_code)
            print(found_msg)
            speak_text(found_msg, lang_code) # Speak count

            for i, (_, appt) in enumerate(matches, 1):
                appt_details = translate_text(f"{i}. Date: {appt.get('date', 'N/A')}, Time: {appt.get('time', 'N/A')}, Meeting: {appt.get('person', 'N/A')}", 'en', lang_code)
                print(appt_details)

            while True:
                try:
                    choice_msg = translate_text(f"Enter the number of the appointment to cancel (1-{len(matches)}), or 0 to abort: ", 'en', lang_code)
                    print(choice_msg, end="")
                    speak_text(choice_msg, lang_code) # Speak prompt
                    choice = int(input())

                    if choice == 0:
                        op_cancel_msg = translate_text("Operation canceled.", 'en', lang_code)
                        print(op_cancel_msg)
                        speak_text(op_cancel_msg, lang_code) # Speak cancellation
                        return
                    if 1 <= choice <= len(matches):
                        appointment_to_cancel_id, _ = matches[choice-1]
                        break # Valid choice made
                    else:
                        range_msg = translate_text(f"Invalid choice. Please enter a number between 1 and {len(matches)} or 0.", 'en', lang_code)
                        print(range_msg)
                        speak_text(range_msg, lang_code) # Speak error
                except ValueError:
                    num_error = translate_text("Invalid input. Please enter a number.", 'en', lang_code)
                    print(num_error)
                    speak_text(num_error, lang_code) # Speak error
        else:
            # Only one match found
            appointment_to_cancel_id, appt_details = matches[0]
            details_msg = translate_text(f"Found appointment: Date: {appt_details.get('date', 'N/A')}, Time: {appt_details.get('time', 'N/A')}, Meeting: {appt_details.get('person', 'N/A')}", 'en', lang_code)
            print(details_msg)

        # Confirmation for the selected appointment
        if appointment_to_cancel_id:
            confirm_msg = translate_text("Are you sure you want to cancel this appointment? (yes/no): ", 'en', lang_code)
            print(confirm_msg, end="")
            speak_text(confirm_msg, lang_code) # Speak confirmation prompt
            confirmation = input().strip().lower()

            # Check both original and translated "yes"
            yes_translated = translate_text("yes", 'en', lang_code).lower()
            if confirmation == "yes" or confirmation == yes_translated:
                collection.delete_one({"_id": appointment_to_cancel_id})
                success_msg = translate_text("✅ Your appointment has been canceled successfully!", 'en', lang_code)
                print(success_msg)
                speak_text(success_msg, lang_code) # Speak success
            else:
                cancel_msg = translate_text("Operation canceled. Appointment was not removed.", 'en', lang_code)
                print(cancel_msg)
                speak_text(cancel_msg, lang_code) # Speak cancellation

    except Exception as e:
        logging.error(f"Cancellation error: {str(e)}")
        error_msg = translate_text(f"❌ Cancellation failed: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error


# Reschedule an appointment with multilingual support
def reschedule_appointment(lang_code='en', enable_tts=False, details=None): # Pass enable_tts flag
    header_msg = translate_text("\nReschedule Appointment", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    # --- Step 1: Find the appointment to reschedule ---
    if details:
        # If details are passed (e.g., from future voice command parsing)
        name, phone, old_date_search = details['name'], details['phone'], details.get('old_date')
    else:
        name_msg = translate_text("Please provide your name: ", 'en', lang_code)
        print(name_msg, end="")
        speak_text(name_msg, lang_code) # Speak prompt
        name = input()

        phone_msg = translate_text("Enter your phone number (10 digits): ", 'en', lang_code)
        while True:
            print(phone_msg, end="")
            speak_text(phone_msg, lang_code) # Speak prompt
            phone = input()
            if validate_phone(phone):
                break
            phone_error = translate_text("Invalid phone number. Please enter a valid 10-digit phone number.", 'en', lang_code)
            print(phone_error)
            speak_text(phone_error, lang_code) # Speak error

        date_msg = translate_text("Enter the current appointment date (YYYY-MM-DD) or press Enter to search all for this name/phone: ", 'en', lang_code)
        print(date_msg, end="")
        speak_text(date_msg, lang_code) # Speak prompt
        old_date_search = input()
        if old_date_search and not validate_date(old_date_search):
            date_error = translate_text("Invalid date format. Searching all appointments for this name/phone.", 'en', lang_code)
            print(date_error)
            speak_text(date_error, lang_code) # Speak error
            old_date_search = ""

    try:
        searching_msg = translate_text("Searching for appointment to reschedule...", 'en', lang_code)
        print(searching_msg)

        appointments = list(collection.find())
        matches = []

        for appointment_doc in appointments:
            try:
                decrypted_data = decrypt_data(appointment_doc["data"])
                if decrypted_data:
                    name_match = decrypted_data.get("name", "").lower() == name.lower()
                    phone_match = decrypted_data.get("phone", "") == phone
                    date_match = (not old_date_search or old_date_search == decrypted_data.get("date", ""))

                    if name_match and phone_match and date_match:
                        matches.append((appointment_doc["_id"], decrypted_data))
            except Exception as e:
                logging.error(f"Error decrypting data during reschedule search: {str(e)}")

        if not matches:
            not_found_msg = translate_text("No matching appointments found to reschedule.", 'en', lang_code)
            print(not_found_msg)
            speak_text(not_found_msg, lang_code) # Speak info
            return

        appointment_to_reschedule_id = None
        old_appointment_data = None

        if len(matches) > 1:
            found_msg = translate_text(f"\nFound {len(matches)} matching appointments:", 'en', lang_code)
            print(found_msg)
            speak_text(found_msg, lang_code) # Speak count

            for i, (_, appt) in enumerate(matches, 1):
                appt_details = translate_text(f"{i}. Date: {appt.get('date', 'N/A')}, Time: {appt.get('time', 'N/A')}, Meeting: {appt.get('person', 'N/A')}", 'en', lang_code)
                print(appt_details)

            while True:
                try:
                    choice_msg = translate_text(f"Enter the number of the appointment to reschedule (1-{len(matches)}), or 0 to abort: ", 'en', lang_code)
                    print(choice_msg, end="")
                    speak_text(choice_msg, lang_code) # Speak prompt
                    choice = int(input())

                    if choice == 0:
                        op_cancel_msg = translate_text("Operation canceled.", 'en', lang_code)
                        print(op_cancel_msg)
                        speak_text(op_cancel_msg, lang_code) # Speak cancellation
                        return
                    if 1 <= choice <= len(matches):
                        appointment_to_reschedule_id, old_appointment_data = matches[choice-1]
                        break
                    else:
                        range_msg = translate_text(f"Invalid choice. Please enter a number between 1 and {len(matches)} or 0.", 'en', lang_code)
                        print(range_msg)
                        speak_text(range_msg, lang_code) # Speak error
                except ValueError:
                    num_error = translate_text("Invalid input. Please enter a number.", 'en', lang_code)
                    print(num_error)
                    speak_text(num_error, lang_code) # Speak error
        else:
            # Only one match
            appointment_to_reschedule_id, old_appointment_data = matches[0]
            details_msg = translate_text(f"Found appointment: Date: {old_appointment_data.get('date', 'N/A')}, Time: {old_appointment_data.get('time', 'N/A')}, Meeting: {old_appointment_data.get('person', 'N/A')}", 'en', lang_code)
            print(details_msg)

        if not appointment_to_reschedule_id:
             # Should not happen if logic is correct, but as a safeguard
             abort_msg = translate_text("Could not select an appointment. Aborting reschedule.", 'en', lang_code)
             print(abort_msg)
             speak_text(abort_msg, lang_code) # Speak abort
             return

        # --- Step 2: Get new details ---
        current_msg = translate_text("\nCurrent appointment details:", 'en', lang_code)
        print(current_msg)
        display_table([old_appointment_data]) # Display current details nicely

        new_details_msg = translate_text("\nEnter new appointment details:", 'en', lang_code)
        print(new_details_msg)

        new_date_msg = translate_text(f"New date (YYYY-MM-DD) [Current: {old_appointment_data.get('date', 'N/A')}]: ", 'en', lang_code)
        while True:
            print(new_date_msg, end="")
            speak_text(new_date_msg, lang_code) # Speak prompt
            new_date = input()
            if validate_date(new_date):
                break
            date_error = translate_text("Invalid date format. Please enter the date in YYYY-MM-DD format.", 'en', lang_code)
            print(date_error)
            speak_text(date_error, lang_code) # Speak error

        new_time_msg = translate_text(f"New time (HH:MM) [Current: {old_appointment_data.get('time', 'N/A')}]: ", 'en', lang_code)
        while True:
            print(new_time_msg, end="")
            speak_text(new_time_msg, lang_code) # Speak prompt
            new_time = input()
            if validate_time(new_time):
                break
            time_error = translate_text("Invalid time format. Please enter the time in HH:MM format (24-hour).", 'en', lang_code)
            print(time_error)
            speak_text(time_error, lang_code) # Speak error

        current_person = old_appointment_data.get('person', '')
        new_person_msg = translate_text(f"Meeting with [{current_person}] (press Enter to keep the same): ", 'en', lang_code)
        print(new_person_msg, end="")
        speak_text(new_person_msg, lang_code) # Speak prompt
        new_person_input = input()
        new_person = new_person_input if new_person_input else current_person

        # --- Step 3: Update the appointment ---
        updating_msg = translate_text("Updating appointment...", 'en', lang_code)
        print(updating_msg)

        # Create the updated data dictionary, preserving other fields
        updated_data = old_appointment_data.copy()
        updated_data.update({
            "date": new_date,
            "time": new_time,
            "person": new_person,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        # Remove internal fields before encrypting
        if '_id' in updated_data: del updated_data['_id']
        if '_mongo_id' in updated_data: del updated_data['_mongo_id']
        if 'S.No' in updated_data: del updated_data['S.No']


        encrypted_data = encrypt_data(updated_data)
        collection.update_one({"_id": appointment_to_reschedule_id}, {"$set": {"data": encrypted_data}})

        success_msg = translate_text("✅ Your appointment has been rescheduled successfully!", 'en', lang_code)
        print(success_msg)
        speak_text(success_msg, lang_code) # Speak success

        # Show updated details
        update_msg = translate_text("\nUpdated appointment details:", 'en', lang_code)
        print(update_msg)
        display_table([updated_data]) # Display updated details

    except Exception as e:
        logging.error(f"Rescheduling error: {str(e)}")
        error_msg = translate_text(f"❌ Rescheduling failed: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error


# Show all appointments with multilingual support
def show_appointments(lang_code='en', enable_tts=False): # Pass enable_tts flag
    header_msg = translate_text("\nView All Appointments (Admin Only)", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    employee_id = authenticate_employee(lang_code, enable_tts) # Pass flag
    if not employee_id:
        # Auth message already handled
        return

    try:
        retrieving_msg = translate_text("\nRetrieving appointments...", 'en', lang_code)
        print(retrieving_msg)

        appointments = list(collection.find())
        if not appointments:
            no_appts_msg = translate_text("No appointments found in the database.", 'en', lang_code)
            print(no_appts_msg)
            speak_text(no_appts_msg, lang_code) # Speak info
            return

        decrypted_appointments = []
        for appointment_doc in appointments:
            try:
                if "data" in appointment_doc:
                    decrypted_data = decrypt_data(appointment_doc["data"])
                    if decrypted_data:
                        decrypted_appointments.append(decrypted_data)
            except Exception as e:
                logging.error(f"Error decrypting appointment during show all: {str(e)}")

        if not decrypted_appointments:
            no_read_msg = translate_text("No readable appointments found in database (possible decryption issue).", 'en', lang_code)
            print(no_read_msg)
            speak_text(no_read_msg, lang_code) # Speak info
            return

        found_msg = translate_text(f"\nFound {len(decrypted_appointments)} appointments:", 'en', lang_code)
        print(found_msg)
        speak_text(found_msg, lang_code) # Speak count

        display_table(decrypted_appointments) # Display table with S.No

        # Export options
        export_prompt = translate_text("\nWould you like to export this data? (csv/json/pdf/no): ", 'en', lang_code)
        print(export_prompt, end="")
        speak_text(export_prompt, lang_code) # Speak prompt
        export_choice = input().strip().lower()
        export_choice_en = translate_text(export_choice, lang_code, 'en').lower() # Translate choice for comparison

        filename_base = f"appointments_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        if export_choice_en == "csv":
            try:
                df = pd.DataFrame(decrypted_appointments)
                filename = f"{filename_base}.csv"
                df.to_csv(filename, index=False, encoding='utf-8-sig') # Use utf-8-sig for Excel compatibility
                export_success_msg = translate_text(f"✅ Data exported to {filename}", 'en', lang_code)
                print(export_success_msg)
                speak_text(export_success_msg, lang_code) # Speak success
            except Exception as e:
                 export_fail_msg = translate_text(f"❌ CSV export failed: {e}", 'en', lang_code)
                 print(export_fail_msg)
                 speak_text(export_fail_msg, lang_code) # Speak error

        elif export_choice_en == "json":
            try:
                filename = f"{filename_base}.json"
                with open(filename, "w", encoding='utf-8') as f:
                    json.dump(decrypted_appointments, f, indent=4, default=str, ensure_ascii=False)
                export_success_msg = translate_text(f"✅ Data exported to {filename}", 'en', lang_code)
                print(export_success_msg)
                speak_text(export_success_msg, lang_code) # Speak success
            except Exception as e:
                 export_fail_msg = translate_text(f"❌ JSON export failed: {e}", 'en', lang_code)
                 print(export_fail_msg)
                 speak_text(export_fail_msg, lang_code) # Speak error

        elif export_choice_en == "pdf":
            try:
                filename = f"{filename_base}.pdf"
                pdf = FPDF()
                pdf.add_page()
                # Add unicode font support - DejaVu is common, adjust path if needed
                try:
                    # Try adding a common Unicode font (ensure the .ttf file exists)
                    # Download DejaVuSansCondensed.ttf if you don't have it
                    font_path = "DejaVuSansCondensed.ttf" # Assumes font is in the same directory or system path
                    if not os.path.exists(font_path):
                         # Fallback or provide path
                         print(f"⚠️ Font file {font_path} not found. PDF export might have character issues.")
                         print("Download from: https://dejavu-fonts.github.io/")
                         pdf.set_font("Arial", "", 10) # Fallback to Arial
                    else:
                         pdf.add_font('DejaVu', '', font_path, uni=True)
                         pdf.set_font('DejaVu', '', 10)
                except RuntimeError as re:
                     print(f"⚠️ FPDF font error: {re}. PDF export might have character issues. Using Arial.")
                     pdf.set_font("Arial", "", 10) # Fallback

                pdf.set_font_size(12)
                report_title = translate_text("Appointment Report", 'en', lang_code)
                pdf.cell(0, 10, report_title, ln=True, align="C")

                pdf.set_font_size(10)
                generated_txt = translate_text(f"Generated: {datetime.now().strftime('%Y-%m-%d %H%M%S')}", 'en', lang_code)
                pdf.cell(0, 10, generated_txt, ln=True)
                total_txt = translate_text(f"Total appointments: {len(decrypted_appointments)}", 'en', lang_code)
                pdf.cell(0, 10, total_txt, ln=True)
                pdf.ln(5)

                # Prepare data for PDF table
                df_pdf = pd.DataFrame(decrypted_appointments)
                df_pdf = df_pdf.dropna(axis=1, how='all') # Remove empty columns
                headers = df_pdf.columns.tolist()
                # Translate headers for PDF
                translated_headers = [translate_text(h.replace('_', ' ').title(), 'en', lang_code) for h in headers]

                # Calculate column widths (simple equal width for now)
                num_cols = len(headers)
                available_width = pdf.w - 2 * pdf.l_margin
                col_width = available_width / num_cols if num_cols > 0 else available_width

                # Add table header
                pdf.set_font_size(9)
                pdf.set_fill_color(200, 220, 255) # Light blue header
                for header_text in translated_headers:
                    pdf.cell(col_width, 7, header_text, border=1, align='C', fill=True)
                pdf.ln()

                # Add data rows
                pdf.set_fill_color(255, 255, 255) # White row
                fill = False
                for index, row in df_pdf.iterrows():
                    for col_key in headers:
                        cell_text = str(row.get(col_key, ''))
                        pdf.cell(col_width, 6, cell_text, border=1, align='L', fill=fill)
                    pdf.ln()
                    fill = not fill # Alternate row color slightly if desired

                pdf.output(filename)
                export_success_msg = translate_text(f"✅ Data exported to {filename}", 'en', lang_code)
                print(export_success_msg)
                speak_text(export_success_msg, lang_code) # Speak success
            except ImportError:
                 print("⚠️ FPDF library not found. Cannot export to PDF. Install with 'pip install fpdf'")
            except Exception as e:
                logging.error(f"PDF export error: {str(e)}")
                error_msg = translate_text(f"❌ PDF export failed: {str(e)}", 'en', lang_code)
                print(error_msg)
                speak_text(error_msg, lang_code) # Speak error

    except Exception as e:
        logging.error(f"Error retrieving appointments: {str(e)}")
        error_msg = translate_text(f"❌ Error retrieving appointments: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error


# Delete all data with multilingual support
def delete_all_data(lang_code='en', enable_tts=False): # Pass enable_tts flag
    warning_msg = translate_text("\n⚠️ DANGER: Delete All Data", 'en', lang_code)
    print(warning_msg)
    print("=" * (len(warning_msg) - 2)) # Adjust for emoji width

    caution_msg = translate_text("This will permanently delete ALL appointments from the database.", 'en', lang_code)
    print(caution_msg)
    speak_text(caution_msg, lang_code) # Speak caution

    employee_id = authenticate_employee(lang_code, enable_tts) # Pass flag
    if not employee_id:
        # Auth message handled
        return

    confirm_prompt = translate_text("This action cannot be undone. Type 'DELETE ALL DATA' exactly to confirm: ", 'en', lang_code)
    print(confirm_prompt, end="")
    speak_text(confirm_prompt, lang_code) # Speak prompt
    confirmation = input().strip()

    if confirmation == "DELETE ALL DATA":
        try:
            backup_msg = translate_text("Creating final backup before deletion...", 'en', lang_code)
            print(backup_msg)
            speak_text(backup_msg, lang_code) # Speak progress

            success = backup_data(lang_code, enable_tts=False) # Backup without TTS prompts inside
            if not success:
                backup_fail_msg = translate_text("❌ Backup failed. Deletion aborted for safety.", 'en', lang_code)
                print(backup_fail_msg)
                speak_text(backup_fail_msg, lang_code) # Speak error
                return

            deleting_msg = translate_text("Deleting all data...", 'en', lang_code)
            print(deleting_msg)
            speak_text(deleting_msg, lang_code) # Speak progress

            result = collection.delete_many({})
            delete_success_msg = translate_text(f"✅ All data has been deleted. Total records removed: {result.deleted_count}", 'en', lang_code)
            print(delete_success_msg)
            speak_text(delete_success_msg, lang_code) # Speak success
        except Exception as e:
            logging.error(f"Delete operation failed: {str(e)}")
            error_msg = translate_text(f"❌ Delete operation failed: {str(e)}", 'en', lang_code)
            print(error_msg)
            speak_text(error_msg, lang_code) # Speak error
    else:
        cancel_msg = translate_text("Confirmation failed. Operation canceled. No data was deleted.", 'en', lang_code)
        print(cancel_msg)
        speak_text(cancel_msg, lang_code) # Speak cancellation


# Test database connection with multilingual support
def test_connection(lang_code='en', enable_tts=False): # Pass enable_tts flag
    """Tests the MongoDB connection and provides feedback."""
    all_checks_ok = True
    try:
        testing_msg = translate_text("Testing MongoDB connection...", 'en', lang_code)
        print(testing_msg)
        speak_text(testing_msg, lang_code) # Speak progress

        client_test = MongoClient(CONNECTION_STRING, serverSelectionTimeoutMS=5000)
        client_test.admin.command('ping')
        success_msg = translate_text(f"✅ Connected to MongoDB Atlas successfully!", 'en', lang_code)
        print(success_msg)
        speak_text(success_msg, lang_code) # Speak success

        # Check database exists
        databases = client_test.list_database_names()
        if DB_NAME in databases:
            db_exists_msg = translate_text(f"✅ Database '{DB_NAME}' exists.", 'en', lang_code)
            print(db_exists_msg)
            speak_text(db_exists_msg, lang_code) # Speak info

            # Check collection
            db = client_test[DB_NAME]
            collections = db.list_collection_names()
            if COLLECTION_NAME in collections:
                count = db[COLLECTION_NAME].count_documents({})
                collection_msg = translate_text(f"✅ Collection '{COLLECTION_NAME}' exists with {count} documents.", 'en', lang_code)
                print(collection_msg)
                speak_text(collection_msg, lang_code) # Speak info
            else:
                collection_not_found_msg = translate_text(f"⚠️ Collection '{COLLECTION_NAME}' not found. It will be created automatically.", 'en', lang_code)
                print(collection_not_found_msg)
                speak_text(collection_not_found_msg, lang_code) # Speak warning
                all_checks_ok = False # Technically not an error, but good to know

        else:
            db_not_found_msg = translate_text(f"⚠️ Database '{DB_NAME}' not found. It will be created automatically when data is first added.", 'en', lang_code)
            print(db_not_found_msg)
            speak_text(db_not_found_msg, lang_code) # Speak warning
            all_checks_ok = False # Also not an error, but good info

        verified_msg = translate_text("\nConnection verified.", 'en', lang_code)
        print(verified_msg)
        client_test.close()
        return True # Connection itself is okay

    except ConnectionFailure as e:
        logging.error(f"Connection error: {str(e)}")
        error_msg = translate_text(f"❌ Connection error: {str(e)}", 'en', lang_code)
        print(error_msg)
        suggestion_msg = translate_text("Check your network or MongoDB Atlas service status.", 'en', lang_code)
        print(suggestion_msg)
        speak_text(error_msg + ". " + suggestion_msg, lang_code) # Speak error + suggestion
        return False
    except OperationFailure as e:
        logging.error(f"Authentication error: {str(e)}")
        error_msg = translate_text(f"❌ Authentication error: {str(e)}", 'en', lang_code)
        print(error_msg)
        suggestion_msg = translate_text("Check your username and password in the connection string.", 'en', lang_code)
        print(suggestion_msg)
        speak_text(error_msg + ". " + suggestion_msg, lang_code) # Speak error + suggestion
        return False
    except Exception as e:
        logging.error(f"Unexpected error during connection test: {str(e)}")
        error_msg = translate_text(f"❌ Unexpected error during connection test: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error
        return False


# Reception-specific response function (handles non-command input)
def reception_response(user_input_en, lang_code='en', enable_tts=False): # Pass enable_tts flag
    """Generates a response for general queries or unrecognized commands."""
    responses = {
        'appointment': 'You can book an appointment by typing "book".',
        'schedule': 'To manage your appointment schedule, you can use "book", "cancel", or "reschedule".',
        'cancel': 'To cancel an existing appointment, type "cancel".',
        'contact': 'For any further inquiries, please contact IIIT Delhi reception at reception@iiitd.ac.in or call 011-26907400.',
        'help': 'Type "help" to see all available commands.',
        'hours': 'The reception is open from 9:00 AM to 5:00 PM, Monday through Friday.',
        'location': 'IIIT Delhi is located at Okhla Industrial Estate, Phase III, near Govind Puri Metro Station.',
        'directions': 'You can reach IIIT Delhi via the Violet Line of Delhi Metro. The nearest station is Govind Puri.'
    }

    # Check for keywords in the English version of user input
    user_input_lower = user_input_en.lower()
    response_en = None
    for keyword, resp in responses.items():
        if keyword in user_input_lower:
            response_en = resp
            break

    # Default response if no keyword match
    if not response_en:
        response_en = "I'm sorry, I didn't understand that. Type 'help' to see available commands."

    # Translate the chosen English response to the user's language and speak if enabled
    translated_response = translate_text_with_speech(response_en, 'en', lang_code, speak=enable_tts) # Pass flag
    return translated_response


# Generate PDF report for specific appointments based on search criteria
def generate_individual_report(lang_code='en', enable_tts=False):
    """Generates a PDF report for appointments matching search criteria."""
    header_msg = translate_text("\nGenerate Individual Appointment Report (Admin/Reception Only)", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    # Authentication
    employee_id = authenticate_employee(lang_code, enable_tts)
    if not employee_id:
        return

    # Get search criteria
    search_prompt = translate_text("Enter a name, phone number, or date (YYYY-MM-DD) to generate a report for: ", 'en', lang_code)
    print(search_prompt, end="")
    speak_text(search_prompt, lang_code)
    query = input().strip().lower()
    results = []

    if not query:
        empty_query_msg = translate_text("Search query cannot be empty.", 'en', lang_code)
        print(empty_query_msg)
        speak_text(empty_query_msg, lang_code)
        return

    try:
        searching_msg = translate_text("Searching for matching appointments...", 'en', lang_code)
        print(searching_msg)
        speak_text(searching_msg, lang_code)

        appointments = list(collection.find())
        for appointment_doc in appointments:
            try:
                if "data" in appointment_doc:
                    decrypted_data = decrypt_data(appointment_doc["data"])
                    if decrypted_data:
                        # Check against multiple fields
                        match = False
                        if query in decrypted_data.get("name", "").lower(): match = True
                        if query in decrypted_data.get("phone", ""): match = True
                        if query == decrypted_data.get("date", ""): match = True # Exact date match

                        if match:
                            # Add MongoDB ID for reference if needed, but don't include in PDF directly
                            decrypted_data['_mongo_id'] = str(appointment_doc["_id"])
                            results.append(decrypted_data)
            except Exception as e:
                logging.error(f"Error decrypting appointment during report search: {str(e)}")

        if not results:
            not_found_msg = translate_text("No matching appointments found for the report.", 'en', lang_code)
            print(not_found_msg)
            speak_text(not_found_msg, lang_code)
            return

        found_msg = translate_text(f"\nFound {len(results)} matching appointment(s). Generating PDF report...", 'en', lang_code)
        print(found_msg)
        speak_text(found_msg, lang_code)

        # Display the found records before generating PDF
        display_table(results)

        # --- PDF Generation Logic (adapted from show_appointments) ---
        try:
            # Sanitize query for filename
            safe_query = "".join(c if c.isalnum() else "_" for c in query)
            filename_base = f"report_{safe_query}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            filename = f"{filename_base}.pdf"

            pdf = FPDF()
            pdf.add_page()
            # Add unicode font support
            try:
                font_path = "DejaVuSansCondensed.ttf"
                if not os.path.exists(font_path):
                     print(f"⚠️ Font file {font_path} not found. PDF export might have character issues.")
                     pdf.set_font("Arial", "", 10)
                else:
                     pdf.add_font('DejaVu', '', font_path, uni=True)
                     pdf.set_font('DejaVu', '', 10)
            except RuntimeError as re:
                 print(f"⚠️ FPDF font error: {re}. PDF export might have character issues. Using Arial.")
                 pdf.set_font("Arial", "", 10)

            pdf.set_font_size(12)
            report_title = translate_text(f"Appointment Report for query: '{query}'", 'en', lang_code)
            pdf.cell(0, 10, report_title, ln=True, align="C")

            pdf.set_font_size(10)
            generated_txt = translate_text(f"Generated: {datetime.now().strftime('%Y-%m-%d %H%M%S')}", 'en', lang_code)
            pdf.cell(0, 10, generated_txt, ln=True)
            total_txt = translate_text(f"Total matching appointments: {len(results)}", 'en', lang_code)
            pdf.cell(0, 10, total_txt, ln=True)
            pdf.ln(5)

            # Prepare data for PDF table
            df_pdf = pd.DataFrame(results)
            # Drop internal fields before displaying in PDF
            if '_mongo_id' in df_pdf.columns:
                df_pdf = df_pdf.drop('_mongo_id', axis=1)
            if 'S.No' in df_pdf.columns: # S.No might be added by display_table, remove for PDF
                df_pdf = df_pdf.drop('S.No', axis=1)

            df_pdf = df_pdf.dropna(axis=1, how='all') # Remove empty columns
            headers = df_pdf.columns.tolist()
            translated_headers = [translate_text(h.replace('_', ' ').title(), 'en', lang_code) for h in headers]

            # Calculate column widths
            num_cols = len(headers)
            available_width = pdf.w - 2 * pdf.l_margin
            col_width = available_width / num_cols if num_cols > 0 else available_width

            # Add table header
            pdf.set_font_size(9)
            pdf.set_fill_color(200, 220, 255)
            for header_text in translated_headers:
                pdf.cell(col_width, 7, header_text, border=1, align='C', fill=True)
            pdf.ln()

            # Add data rows
            pdf.set_fill_color(255, 255, 255)
            fill = False
            for index, row in df_pdf.iterrows():
                for col_key in headers:
                    cell_text = str(row.get(col_key, ''))
                    # Handle potential encoding issues for PDF cell text
                    try:
                        # FPDF expects latin-1 by default unless using unicode fonts
                        # If using DejaVu, it should handle unicode directly
                        pdf.cell(col_width, 6, cell_text, border=1, align='L', fill=fill)
                    except UnicodeEncodeError:
                        # Fallback for characters not supported by the font/encoding
                        pdf.cell(col_width, 6, '<?>', border=1, align='L', fill=fill)
                        logging.warning(f"Could not encode character in cell: {cell_text}")

                pdf.ln()
                fill = not fill

            pdf.output(filename)
            export_success_msg = translate_text(f"✅ PDF report generated successfully: {filename}", 'en', lang_code)
            print(export_success_msg)
            speak_text(export_success_msg, lang_code)

        except ImportError:
             print("⚠️ FPDF library not found. Cannot generate PDF report. Install with 'pip install fpdf'")
             speak_text(translate_text("FPDF library not found. Cannot generate PDF report.", 'en', lang_code), lang_code)
        except Exception as e:
            logging.error(f"PDF generation error: {str(e)}")
            error_msg = translate_text(f"❌ PDF report generation failed: {str(e)}", 'en', lang_code)
            print(error_msg)
            speak_text(error_msg, lang_code)

    except Exception as e:
        logging.error(f"Error generating individual report: {str(e)}")
        error_msg = translate_text(f"❌ Error generating report: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code)


# Show help menu with multilingual support (MODIFIED)
def show_help(lang_code='en', enable_tts=False): # Pass enable_tts flag
    """Displays the help menu and optionally speaks a summary."""
    header = translate_text("\nAvailable Commands:", 'en', lang_code)
    print(header)
    print("-" * len(header))

    commands = [
        "book         - Book a new appointment",
        "cancel       - Cancel an existing appointment",
        "reschedule   - Change an existing appointment",
        "search       - Find appointments (admin/reception only)",
        "show         - View all appointments (admin only)",
        "report       - Generate PDF report for specific appointments (admin/reception only)", # Added command
        "delete record- Delete a specific appointment by S.No (admin only)",
        "backup       - Create a backup of all data (admin only)",
        "delete all   - Remove all appointments (admin only)",
        "test         - Test database connection",
        "speech on    - Enable text-to-speech output",
        "speech off   - Disable text-to-speech output",
        "help         - Show this help menu",
        "exit         - Close the application"
    ]

    help_text_full = ""
    for command in commands:
        translated = translate_text(command, 'en', lang_code)
        print(translated)
        help_text_full += translated + "\n"

    # Speak a shortened help message if TTS is enabled
    if enable_tts:
        help_speech_en = "Here are the main commands: book, cancel, reschedule, search, report, help, and exit. You can also turn speech on or off." # Added report
        help_speech_translated = translate_text(help_speech_en, 'en', lang_code)
        speak_text(help_speech_translated, lang_code) # speak_text checks flag


def check_requirements():
    """Checks if necessary libraries are installed."""
    missing = []
    try: import deep_translator
    except ImportError: missing.append("deep_translator")
    try: import speech_recognition
    except ImportError: missing.append("SpeechRecognition")
    try: import pymongo
    except ImportError: missing.append("pymongo")
    try: import gtts
    except ImportError: missing.append("gTTS")
    try: import pandas
    except ImportError: missing.append("pandas")
    try: import tabulate
    except ImportError: missing.append("tabulate")
    try: import fpdf
    except ImportError: missing.append("fpdf")
    try: import cryptography
    except ImportError: missing.append("cryptography")
    # Flask check removed as it wasn't used in the final code provided
    # try: import flask # Check for Flask
    # except ImportError: missing.append("Flask")

    # PyAudio check
    try:
        r = sr.Recognizer()
        with sr.Microphone() as source: pass
    except ImportError:
         missing.append("PyAudio (required by SpeechRecognition for microphone)")
    except OSError as e:
         print(f"⚠️ Warning: Microphone access issue ({e}). Voice input might not work.")
         print("   Ensure PyAudio is installed correctly and microphone permissions are granted.")
    except Exception as e:
         print(f"⚠️ Warning: Could not initialize microphone ({e}). Voice input might not work.")


    if missing:
        print("❌ Missing required Python packages:")
        for pkg in missing:
            print(f"   - {pkg}")
        print("\nPlease install them using pip:")
        install_command = f"pip install {' '.join(missing)}"
        print(f"   {install_command}")
        if "PyAudio" in missing:
            print("\n   Note: PyAudio installation might require system dependencies.")
            print("   See: https://pypi.org/project/PyAudio/")
        return False
    return True


# Delete record by S.No with multilingual support (NEW FUNCTION)
def delete_record_by_sno(lang_code='en', enable_tts=False): # Pass enable_tts flag
    """Delete a specific appointment by its serial number."""
    header_msg = translate_text("\nDelete Individual Record (Admin Only)", 'en', lang_code)
    print(header_msg)
    print("=" * len(header_msg))

    # Require admin authentication first
    employee_id = authenticate_employee(lang_code, enable_tts) # Pass flag
    if not employee_id:
        # Auth message already handled in authenticate_employee
        return

    # First, let's display all records with serial numbers
    try:
        retrieving_msg = translate_text("\nRetrieving appointments...", 'en', lang_code)
        print(retrieving_msg)

        appointments = list(collection.find())
        if not appointments:
            no_appts_msg = translate_text("No appointments found in the database.", 'en', lang_code)
            print(no_appts_msg)
            speak_text(no_appts_msg, lang_code) # Speak info
            return

        decrypted_appointments = []
        for i, appointment_doc in enumerate(appointments, 1): # Add S.No during retrieval
            try:
                if "data" in appointment_doc:
                    decrypted_data = decrypt_data(appointment_doc["data"])
                    if decrypted_data:
                        # Add MongoDB ID for reference when deleting
                        decrypted_data['_mongo_id'] = str(appointment_doc["_id"])
                        # Add S.No field
                        decrypted_data['S.No'] = i
                        decrypted_appointments.append(decrypted_data)
            except Exception as e:
                logging.error(f"Error decrypting appointment: {str(e)}")

        if not decrypted_appointments:
            no_read_msg = translate_text("No readable appointments found.", 'en', lang_code)
            print(no_read_msg)
            speak_text(no_read_msg, lang_code) # Speak info
            return

        found_msg = translate_text(f"\nFound {len(decrypted_appointments)} appointments:", 'en', lang_code)
        print(found_msg)
        speak_text(found_msg, lang_code) # Speak count

        # Display table with serial numbers
        display_data = display_table(decrypted_appointments) # display_table now handles S.No

        if not display_data: # Check if display_table returned data
            error_display_msg = translate_text("Error displaying data. Cannot proceed with deletion.", 'en', lang_code)
            print(error_display_msg)
            speak_text(error_display_msg, lang_code)
            return

        # Ask for the S.No to delete
        sno_prompt = translate_text("\nEnter the S.No of the record you want to delete (0 to cancel): ", 'en', lang_code)
        print(sno_prompt, end="")
        speak_text(sno_prompt, lang_code) # Speak prompt

        try:
            sno = int(input().strip())

            if sno == 0:
                cancel_msg = translate_text("Operation canceled.", 'en', lang_code)
                print(cancel_msg)
                speak_text(cancel_msg, lang_code) # Speak cancellation
                return

            if sno < 1 or sno > len(decrypted_appointments):
                invalid_msg = translate_text(f"Invalid S.No. Please enter a number between 1 and {len(decrypted_appointments)}.", 'en', lang_code)
                print(invalid_msg)
                speak_text(invalid_msg, lang_code) # Speak error
                return

            # Get the record to delete using the S.No from the displayed data
            record_to_delete = None
            for record in display_data: # Use the data returned by display_table
                if record.get('S.No') == sno:
                    record_to_delete = record
                    break

            if not record_to_delete or '_mongo_id' not in record_to_delete:
                error_msg = translate_text("Failed to identify the record to delete.", 'en', lang_code)
                print(error_msg)
                speak_text(error_msg, lang_code) # Speak error
                return

            # Get confirmation
            record_details = f"{record_to_delete.get('name', 'N/A')}, {record_to_delete.get('date', 'N/A')}, {record_to_delete.get('time', 'N/A')}"
            confirm_msg = translate_text(f"Are you sure you want to delete this appointment for {record_details}? (yes/no): ", 'en', lang_code)
            print(confirm_msg, end="")
            speak_text(confirm_msg, lang_code) # Speak confirmation prompt

            confirmation = input().strip().lower()
            yes_translated = translate_text("yes", 'en', lang_code).lower()

            if confirmation == "yes" or confirmation == yes_translated:
                # Delete the record using the MongoDB ID
                mongo_id = record_to_delete['_mongo_id']
                result = collection.delete_one({"_id": ObjectId(mongo_id)}) # Use ObjectId

                if result.deleted_count == 1:
                    success_msg = translate_text("✅ Record deleted successfully!", 'en', lang_code)
                    print(success_msg)
                    speak_text(success_msg, lang_code) # Speak success
                else:
                    fail_msg = translate_text("❌ Failed to delete the record.", 'en', lang_code)
                    print(fail_msg)
                    speak_text(fail_msg, lang_code) # Speak failure
            else:
                cancel_msg = translate_text("Operation canceled. No records were deleted.", 'en', lang_code)
                print(cancel_msg)
                speak_text(cancel_msg, lang_code) # Speak cancellation

        except ValueError:
            num_error = translate_text("Invalid input. Please enter a number.", 'en', lang_code)
            print(num_error)
            speak_text(num_error, lang_code) # Speak error

    except Exception as e:
        logging.error(f"Error deleting record: {str(e)}")
        error_msg = translate_text(f"❌ Error: {str(e)}", 'en', lang_code)
        print(error_msg)
        speak_text(error_msg, lang_code) # Speak error


# Conversational Chatbot Main Loop (MODIFIED)
def chatbot():
    """Main function to run the chatbot interface."""
    global enable_tts # Allow modification of the global flag

    # Get user's language preference
    lang_code, lang_name = get_language_choice()
    print(f"Language set to: {lang_name} ({lang_code})")

    # Translate common commands to the selected language
    exit_words = get_exit_translations(lang_code)

    # --- TTS Preference ---
    enable_tts = False # Default to off
    tts_pref_msg = translate_text("Would you like to enable text-to-speech output? (yes/no): ", 'en', lang_code)
    print(tts_pref_msg, end="")
    tts_pref = input().strip().lower()
    yes_translated = translate_text("yes", 'en', lang_code).lower()

    if tts_pref == "yes" or tts_pref == yes_translated:
        enable_tts = True
        tts_on_msg = translate_text("Text-to-speech enabled.", 'en', lang_code)
        print(tts_on_msg)
        speak_text(tts_on_msg, lang_code) # Speak confirmation
    else:
        tts_off_msg = translate_text("Text-to-speech disabled.", 'en', lang_code)
        print(tts_off_msg)
    # --- End TTS Preference ---

    # Welcome message in selected language (with speech if enabled)
    welcome_msg = "Welcome to IIIT Delhi Reception Management System"
    welcome_translated = translate_text(welcome_msg, 'en', lang_code)
    print("\n" + "="*50)
    print(f"  {welcome_translated}")
    print("="*50)
    speak_text(welcome_translated, lang_code) # Speak welcome

    help_msg = "Type 'help' for available commands."
    help_translated = translate_text(help_msg, 'en', lang_code)
    print(f"{help_translated}")
    speak_text(help_translated, lang_code) # Speak help hint

    # Test connection at startup
    if not test_connection(lang_code, enable_tts): # Pass flag
        warning_msg = "WARNING: Database connection issues detected."
        warning_translated = translate_text(warning_msg, 'en', lang_code)

        proceed_msg = "Do you want to continue anyway? (Functionality might be limited) (yes/no):"
        proceed_translated = translate_text(proceed_msg, 'en', lang_code)

        print(f"⚠️ {warning_translated}")
        speak_text(warning_translated, lang_code) # Speak warning

        print(proceed_translated, end="")
        speak_text(proceed_translated, lang_code) # Speak prompt
        proceed = input().strip().lower()
        proceed_en = translate_text(proceed, lang_code, 'en').lower()

        if proceed != "yes" and proceed_en != "yes":
            exit_msg = "Exiting application due to database issues."
            exit_translated = translate_text_with_speech(exit_msg, 'en', lang_code, speak=enable_tts) # Pass flag
            print(exit_translated)
            return # Exit if user chooses not to continue

    # --- Main Interaction Loop ---
    while True:
        print("\n" + "-"*50)

        # Ask for input method
        input_method_msg = "Choose input method (1: Text, 2: Voice): "
        input_method_translated = translate_text(input_method_msg, 'en', lang_code)
        print(input_method_translated, end="")
        # speak_text(input_method_translated, lang_code) # Can be annoying every time
        input_method = input().strip()

        user_input = ""
        if input_method == "2":
            user_input = get_voice_input(lang_code)
            if user_input is None: # Handle voice input failure
                continue # Ask for input method again
        elif input_method == "1":
            you_msg = "You: "
            you_translated = translate_text(you_msg, 'en', lang_code)
            print(you_translated, end="")
            user_input = input().strip()
        else:
             invalid_choice_msg = translate_text("Invalid choice. Please enter 1 for Text or 2 for Voice.", 'en', lang_code)
             print(invalid_choice_msg)
             speak_text(invalid_choice_msg, lang_code) # Speak error
             continue # Ask for input method again

        print("-"*50)

        if not user_input: # Skip if input is empty
            continue

        # Translate user input to English for processing commands
        # Keep original input for potential keyword matching in other languages if needed
        english_input = translate_text(user_input, lang_code, 'en').lower()
        user_input_lower = user_input.lower() # Keep original case for display if needed

        # --- Command Processing ---

        # Check for Exit command first
        is_exit = False
        for exit_word in exit_words:
            if exit_word in user_input_lower: # Check in original language first
                 is_exit = True
                 break
        if not is_exit and "exit" in english_input: # Check English translation
             is_exit = True

        if is_exit:
            confirm_msg = "Are you sure you want to exit? (yes/no):"
            confirm_translated = translate_text(confirm_msg, 'en', lang_code)
            print(confirm_translated, end="")
            speak_text(confirm_translated, lang_code) # Speak prompt

            confirmation = input().strip().lower()
            confirmation_en = translate_text(confirmation, lang_code, 'en').lower()

            if confirmation == "yes" or confirmation_en == "yes":
                goodbye_msg = "Goodbye! Thank you for using IIIT Delhi Reception Management System."
                goodbye_translated = translate_text_with_speech(goodbye_msg, 'en', lang_code, speak=enable_tts) # Pass flag
                print(goodbye_translated)
                break # Exit the while loop
            else:
                continue_msg = "Continuing..."
                continue_translated = translate_text_with_speech(continue_msg, 'en', lang_code, speak=enable_tts) # Pass flag
                print(continue_translated)
                continue # Continue the loop

        # Check for TTS toggle commands
        elif "speech on" in english_input or "enable speech" in english_input:
            if not enable_tts:
                enable_tts = True
                tts_on_msg = "Text-to-speech has been enabled."
                tts_on_translated = translate_text_with_speech(tts_on_msg, 'en', lang_code, speak=True) # Speak confirmation
                print(tts_on_translated)
            else:
                tts_already_on_msg = translate_text("Text-to-speech is already enabled.", 'en', lang_code)
                print(tts_already_on_msg)
                speak_text(tts_already_on_msg, lang_code) # Speak info
            continue # Go to next iteration

        elif "speech off" in english_input or "disable speech" in english_input:
            if enable_tts:
                enable_tts = False
                tts_off_msg = "Text-to-speech has been disabled."
                tts_off_translated = translate_text(tts_off_msg, 'en', lang_code) # Don't speak this one
                print(tts_off_translated)
            else:
                tts_already_off_msg = translate_text("Text-to-speech is already disabled.", 'en', lang_code)
                print(tts_already_off_msg)
                # No speech here as it's already off
            continue # Go to next iteration

        # Process other commands based on translated English input
        elif "reschedule" in english_input:
            reschedule_appointment(lang_code, enable_tts) # Pass flag
        elif "book" in english_input:
            book_appointment(lang_code, enable_tts) # Pass flag
        elif "cancel" in english_input:
            cancel_appointment(lang_code, enable_tts) # Pass flag
        elif "show" in english_input:
            show_appointments(lang_code, enable_tts) # Pass flag
        elif "report" in english_input: # New command check
            generate_individual_report(lang_code, enable_tts) # Call the new function
        elif "delete all" in english_input:
            delete_all_data(lang_code, enable_tts) # Pass flag
        elif "delete record" in english_input: # New command check
            delete_record_by_sno(lang_code, enable_tts) # Pass flag
        elif "search" in english_input:
            search_appointments(lang_code, enable_tts) # Pass flag
        elif "backup" in english_input:
            backup_data(lang_code, enable_tts) # Pass flag
        elif "test" in english_input:
            test_connection(lang_code, enable_tts) # Pass flag
        elif "help" in english_input:
            show_help(lang_code, enable_tts) # Pass flag
        else:
            # Use reception-focused responses if no command matched
            response = reception_response(english_input, lang_code, enable_tts) # Pass flag
            print(response) # Response is already translated and potentially spoken

# --- Application Entry Point ---
if __name__ == "__main__":
    print("Starting Reception Management System...")
    if not check_requirements():
        print("\nPlease install the missing packages and restart the application.")
        exit(1)

    client = None # Initialize client to None
    collection = None # Initialize collection to None
    try:
        # Initialize the database connection
        client, collection = init_db()
        # Start the main chatbot loop only if DB init was successful
        chatbot()

    except KeyboardInterrupt:
         print("\nExiting application via Keyboard Interrupt.")
         # Perform cleanup if needed
    except Exception as e:
        # Catch any unexpected errors during startup or runtime
        logging.critical(f"An unexpected critical error occurred: {str(e)}", exc_info=True)
        print(f"\n❌ An unexpected critical error occurred: {str(e)}")
        print("   Please check the logs for more details.")
    finally:
        # Ensure MongoDB connection is closed
        if client is not None:
            client.close()
            logging.info("MongoDB connection closed.")
        # Clean up any remaining temp audio files
        print("\nCleaning up temporary files...")
        remaining_files = list(temp_audio_files) # Copy list as cleanup modifies it
        for f in remaining_files:
            cleanup_audio_file(f)
        print("Exiting.")