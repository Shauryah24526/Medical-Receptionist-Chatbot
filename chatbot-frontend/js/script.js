document.addEventListener('DOMContentLoaded', () => {
    const chatBox = document.getElementById('chat-box');
    const userInput = document.getElementById('user-input');
    const sendButton = document.getElementById('send-button');
    const langSelect = document.getElementById('lang-select');
    const typingIndicator = document.getElementById('typing-indicator'); // Get indicator element
    const micButton = document.getElementById('mic-button'); // Get mic button
    const ttsToggleButton = document.getElementById('tts-toggle-button'); // Get TTS toggle button

    // Use dynamic API URL based on current origin
    const apiUrl = window.location.origin + '/chat';
    let currentLangCode = langSelect.value;
    let isTtsEnabled = true; // TTS is ON by default

    // --- Initial TTS Button State ---
    function updateTtsButtonState() {
        if (isTtsEnabled) {
            ttsToggleButton.classList.remove('tts-off');
            ttsToggleButton.textContent = '🔊';
            ttsToggleButton.title = "Mute Speech Output";
        } else {
            ttsToggleButton.classList.add('tts-off');
            ttsToggleButton.textContent = '🔇'; // Muted speaker icon
            ttsToggleButton.title = "Unmute Speech Output";
        }
    }
    updateTtsButtonState(); // Set initial state

    // --- Speech Recognition Setup ---
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition;
    let isRecording = false;

    if (SpeechRecognition) {
        recognition = new SpeechRecognition();
        recognition.continuous = false; // Process single utterance
        recognition.lang = currentLangCode; // Initial language
        recognition.interimResults = false;
        recognition.maxAlternatives = 1;

        recognition.onresult = (event) => {
            const transcript = event.results[0][0].transcript;
            userInput.value = transcript; // Put transcript in input box
            sendMessage(); // Automatically send the message
        };

        recognition.onerror = (event) => {
            console.error('Speech recognition error:', event.error);
            let errorMsg = 'Speech recognition error';
            if (event.error === 'no-speech') {
                errorMsg = 'No speech detected. Please try again.';
            } else if (event.error === 'audio-capture') {
                errorMsg = 'Microphone error. Please ensure it is connected and permissions are granted.';
            } else if (event.error === 'not-allowed') {
                errorMsg = 'Microphone access denied. Please allow microphone access in your browser settings.';
            }
            addMessage(errorMsg, 'bot');
        };

        recognition.onstart = () => {
            isRecording = true;
            micButton.classList.add('recording');
            micButton.title = "Stop Recording";
            userInput.placeholder = "Listening...";
        };

        recognition.onend = () => {
            isRecording = false;
            micButton.classList.remove('recording');
            micButton.title = "Use Voice Input";
            userInput.placeholder = "Type your message here...";
        };

    } else {
        console.warn("Speech Recognition not supported in this browser.");
        micButton.style.display = 'none'; // Hide mic button if not supported
    }
    // --- End Speech Recognition Setup ---

    // Function to add a standard text message
    function addMessage(message, sender) {
        window.requestAnimationFrame(() => {
            const messageDiv = document.createElement('div');
            messageDiv.classList.add('message', sender === 'user' ? 'user-message' : 'bot-message');
            messageDiv.style.willChange = 'transform, opacity';
            const avatarDiv = document.createElement('div');
            avatarDiv.classList.add('avatar');
            avatarDiv.textContent = sender === 'user' ? '🧑' : '🤖';
            const bubbleDiv = document.createElement('div');
            bubbleDiv.classList.add('bubble');
            bubbleDiv.innerHTML = message.replace(/\n/g, '<br>'); // Replace newlines with <br>
            messageDiv.appendChild(avatarDiv);
            messageDiv.appendChild(bubbleDiv);
            chatBox.appendChild(messageDiv);
            chatBox.scrollTop = chatBox.scrollHeight;
        });
    }

    // Function to display the list of appointments
    function displayAppointments(appointments) {
        const messageDiv = document.createElement('div');
        messageDiv.classList.add('message', 'bot-message', 'appointment-list'); // Add specific class

        if (!appointments || appointments.length === 0) {
            const p = document.createElement('p');
            p.textContent = "No appointments found.";
            messageDiv.appendChild(p);
        } else {
            const title = document.createElement('h4');
            title.textContent = "Appointments List:";
            messageDiv.appendChild(title);

            const table = document.createElement('table');
            const thead = table.createTHead();
            const tbody = table.createTBody();
            const headerRow = thead.insertRow();

            // Define headers (adjust as needed)
            const headers = ['Name', 'Phone', 'Email', 'Date', 'Time', 'Meeting With'];
            headers.forEach(text => {
                const th = document.createElement('th');
                th.textContent = text;
                headerRow.appendChild(th);
            });

            // Populate table rows
            appointments.forEach(appt => {
                const row = tbody.insertRow();
                // Handle potential errors or missing data in appointment objects
                if (appt.error) {
                    const cell = row.insertCell();
                    cell.colSpan = headers.length;
                    cell.textContent = `Error loading appointment (${appt._mongo_id || 'N/A'}): ${appt.error}`;
                    cell.style.color = 'red';
                    cell.style.fontStyle = 'italic';
                } else {
                    row.insertCell().textContent = appt.name || 'N/A';
                    row.insertCell().textContent = appt.phone || 'N/A';
                    row.insertCell().textContent = appt.email || 'N/A';
                    row.insertCell().textContent = appt.date || 'N/A';
                    row.insertCell().textContent = appt.time || 'N/A';
                    row.insertCell().textContent = appt.person || 'N/A';
                }
            });

            messageDiv.appendChild(table);
        }

        chatBox.appendChild(messageDiv);
        scrollToBottom();
    }

    // Function to display a single appointment report
    function displaySingleAppointmentReport(appointment) {
        const messageDiv = document.createElement('div');
        messageDiv.classList.add('message', 'bot-message', 'single-appointment-report'); // Add specific class

        if (!appointment || Object.keys(appointment).length === 0) {
            const p = document.createElement('p');
            p.textContent = "Could not display appointment details.";
            messageDiv.appendChild(p);
        } else {
            const title = document.createElement('h4');
            title.textContent = "Booking Confirmation Report:";
            messageDiv.appendChild(title);

            const detailsList = document.createElement('ul');
            detailsList.classList.add('report-details');

            // Define fields to display in the report
            const fields = {
                'Name': appointment.name,
                'Phone': appointment.phone,
                'Email': appointment.email,
                'Date': appointment.date,
                'Time': appointment.time,
                'Meeting With': appointment.person,
                'Booked At': appointment.created_at
            };

            for (const [label, value] of Object.entries(fields)) {
                if (value) { // Only display if value exists
                    const li = document.createElement('li');
                    const strong = document.createElement('strong');
                    strong.textContent = `${label}: `;
                    li.appendChild(strong);
                    li.appendChild(document.createTextNode(value));
                    detailsList.appendChild(li);
                }
            }
            messageDiv.appendChild(detailsList);
        }

        chatBox.appendChild(messageDiv);
        scrollToBottom();
    }

    function playAudio(audioUrl) {
        if (audioUrl && isTtsEnabled) { // Only play if TTS is enabled
            const fullAudioUrl = `${window.location.origin}${audioUrl}`;
            console.log("Playing audio:", fullAudioUrl);
            const audio = new Audio(fullAudioUrl);
            audio.play().catch(e => console.error("Error playing audio:", e));
        }
    }

    function scrollToBottom() {
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    // Function to show/hide typing indicator
    function showTypingIndicator(show) {
        typingIndicator.style.display = show ? 'flex' : 'none';
    }

    async function sendMessage(messageText = null) {
        const textToSend = messageText !== null ? messageText : userInput.value.trim();
        const isInitialMessage = messageText === '__INIT__';

        if (!textToSend) return;

        if (!isInitialMessage) {
            addMessage(textToSend, 'user');
            userInput.value = '';
        } else {
            chatBox.innerHTML = '';
        }

        showTypingIndicator(true); // Show indicator before sending
        sendButton.disabled = true; // Disable send button while processing
        userInput.disabled = true; // Disable input field
        micButton.disabled = true; // Disable mic button during processing
        ttsToggleButton.disabled = true; // Disable TTS button during processing

        try {
            const response = await fetch(apiUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: textToSend, lang_code: currentLangCode, enable_tts: isTtsEnabled }),
            });

            if (!response.ok) {
                let errorMsg = `HTTP error! status: ${response.status}`;
                try { const errorData = await response.json(); errorMsg = errorData.error || errorMsg; } catch (e) { /* Ignore */ }
                throw new Error(errorMsg);
            }

            const data = await response.json();

            // --- Filter Help Command Output for Visitors ---
            const helpHeader = "Available Commands:";
            if (
                data.debug_en_response &&
                data.debug_en_response.startsWith(helpHeader) &&
                (!data.auth_status || data.auth_status === 'pending' || data.auth_status === 'cancelled')
            ) {
                // Only show visitor commands
                const allowed = ['book', 'cancel', 'reschedule', 'exit', 'help'];
                const lines = data.response_text.split('\n');
                const filtered = [lines[0], ...lines.filter((line, idx) => {
                    if (idx === 0) return false;
                    const cmd = line.trim().split(' ')[0].toLowerCase();
                    return allowed.includes(cmd);
                })];
                data.response_text = filtered.join('\n');
                data.audio_url = null; // Don't play TTS for filtered help
            }
            // --- End Filter ---

            // Display standard text response if available
            if (data.response_text) {
                addMessage(data.response_text, 'bot');
            } else if (data.error && !data.data_payload) { // Show error only if no data payload
                addMessage(`Error: ${data.error}`, 'bot');
            }

            // Display appointments if payload exists and contains 'appointments'
            if (data.data_payload && data.data_payload.appointments) {
                displayAppointments(data.data_payload.appointments);
            }
            // Display single appointment report if payload exists and contains 'appointment_report'
            else if (data.data_payload && data.data_payload.appointment_report) {
                displaySingleAppointmentReport(data.data_payload.appointment_report);
            }

            if (data.audio_url) {
                playAudio(data.audio_url);
            }

            if (data.lang_code && data.lang_code !== currentLangCode) {
                currentLangCode = data.lang_code;
                langSelect.value = currentLangCode;
                console.log("Language updated by backend to:", currentLangCode);
            }

        } catch (error) {
            console.error('Error sending message:', error);
            addMessage(`Sorry, I encountered an error (${error.message}). Please try again.`, 'bot');
        } finally {
            showTypingIndicator(false); // Hide indicator after response/error
            sendButton.disabled = false; // Re-enable send button
            userInput.disabled = false; // Re-enable input field
            micButton.disabled = false; // Re-enable mic button
            ttsToggleButton.disabled = false; // Re-enable TTS button
            userInput.focus(); // Focus back on input field
        }
    }

    // --- Event Listeners ---
    sendButton.addEventListener('click', () => sendMessage());
    userInput.addEventListener('keypress', (event) => { if (event.key === 'Enter') sendMessage(); });

    langSelect.addEventListener('change', (event) => {
        const newLangCode = event.target.value;
        if (newLangCode !== currentLangCode) {
            currentLangCode = newLangCode;
            console.log("Language changed to:", currentLangCode);
            addMessage(`Language set to ${langSelect.options[langSelect.selectedIndex].text}.`, 'bot');
            if (recognition) {
                recognition.lang = currentLangCode; // Update recognition language
            }
        }
    });

    // Mic Button Listener
    if (micButton && recognition) {
        micButton.addEventListener('click', () => {
            if (isRecording) {
                recognition.stop();
            } else {
                try {
                    recognition.lang = currentLangCode; // Ensure correct language before starting
                    recognition.start();
                } catch (e) {
                    console.error("Error starting recognition:", e);
                    addMessage("Could not start voice recognition. Please check permissions and try again.", 'bot');
                }
            }
        });
    }

    // TTS Toggle Button Listener
    ttsToggleButton.addEventListener('click', () => {
        isTtsEnabled = !isTtsEnabled; // Toggle the state
        updateTtsButtonState(); // Update button appearance
        console.log("TTS Enabled:", isTtsEnabled);
    });

    // --- Initial Message Fetch ---
    sendMessage('__INIT__');
});