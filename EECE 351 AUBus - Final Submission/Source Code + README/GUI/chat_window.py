# chat_window.py
import sys
import socket
import threading
import base64
import json
import os
import tempfile
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QByteArray, QUrl
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QTextBrowser, QLineEdit, QMessageBox, QFileDialog
)
from PyQt5.QtGui import QFont, QTextCursor, QPixmap, QImage
from PyQt5.QtMultimedia import QAudioRecorder, QAudioEncoderSettings, QMediaRecorder


class ChatSignals(QObject):
    #Custom signals for thread-safe GUI updates
    message_received = pyqtSignal(str)
    connection_status = pyqtSignal(str)
    enable_send_button = pyqtSignal(bool)


class P2PChatWindow(QMainWindow):
    """
    P2P chat window for driver-passenger communication.
    Can act as server (driver) or client (passenger).
    """

    def __init__(self, username, role="passenger", host=None, port=None, parent=None):
        super().__init__(parent)
        self.username = username
        self.role = role  # "driver" or "passenger"
        self.host = host #host IP
        self.port = port or 6000 #port or default
        self.connection = None
        self.server_socket = None
        self.running = False
        self.signals = ChatSignals()

        # Voice recording
        self.audio_recorder = QAudioRecorder()
        self.recording = False #by default, user is not recording audio
        self.temp_audio_file = None #no recordings yet

        # Store received media files for download
        self.received_media = {}  # Maps button id to file path

        self.setWindowTitle(f"AUBus Chat - {username} ({role})")
        self.setMinimumSize(500, 600)

        self._build_ui()
        self._apply_styles()

        # Connect signals
        self.signals.message_received.connect(self._display_message)
        self.signals.connection_status.connect(self._update_status)
        self.signals.enable_send_button.connect(self._enable_controls)

        # Auto-start based on role
        if role == "driver":
            self._start_server() #driver has to initiate it
        elif role == "passenger" and host:
            self._connect_to_driver()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header
        header = QLabel(f"💬 Chat with {'Passenger' if self.role == 'driver' else 'Driver'}")
        header.setFont(QFont("Arial", 16, QFont.Bold))
        header.setStyleSheet("color: #670f0f; margin-bottom: 8px;")
        layout.addWidget(header)

        # Status label
        self.status_label = QLabel("Connecting...")
        self.status_label.setStyleSheet("color: #999; font-size: 12px;")
        layout.addWidget(self.status_label)

        # Chat display (using QTextBrowser for clickable links)
        self.chat_display = QTextBrowser()
        self.chat_display.setReadOnly(True) #user cannot edit this part
        self.chat_display.setFont(QFont("Arial", 11))
        self.chat_display.setOpenExternalLinks(False)  # Handle links ourselves
        self.chat_display.anchorClicked.connect(self._handle_link_clicked) #the "anchorclicked" signal runs handle_link_clicked
        #anchorClicked is a signal emitted when user clicks on hyperlinks
        layout.addWidget(self.chat_display)

        # Media buttons row
        media_row = QHBoxLayout()
        media_row.setSpacing(8)

        self.photo_btn = QPushButton("📷 Photo")
        self.photo_btn.setObjectName("mediaButton")
        self.photo_btn.clicked.connect(self._send_photo) #signal run send_photo
        self.photo_btn.setEnabled(False)
        media_row.addWidget(self.photo_btn)

        self.video_btn = QPushButton("🎥 Video")
        self.video_btn.setObjectName("mediaButton")
        self.video_btn.clicked.connect(self._send_video) #signal run send_video
        self.video_btn.setEnabled(False)
        media_row.addWidget(self.video_btn)

        self.voice_btn = QPushButton("🎤 Voice Note")
        self.voice_btn.setObjectName("mediaButton")
        self.voice_btn.clicked.connect(self._send_voice) #signal run send_voice
        self.voice_btn.setEnabled(False)
        media_row.addWidget(self.voice_btn)

        media_row.addStretch(1)
        layout.addLayout(media_row)

        # Input area
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.message_input = QLineEdit() #text input to send
        self.message_input.setPlaceholderText("Type your message...")
        self.message_input.returnPressed.connect(self._send_message) #sends when user clicks return/enter on keyboard
        input_row.addWidget(self.message_input)

        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("sendButton")
        self.send_btn.clicked.connect(self._send_message) #signal run send_message
        self.send_btn.setEnabled(False)
        input_row.addWidget(self.send_btn)

        layout.addLayout(input_row)

        # Connection info (for debugging)
        if self.role == "driver":
            info = QLabel(f"📡 Listening on port {self.port}") #driver acts as server
        else:
            info = QLabel(f"📡 Connecting to {self.host}:{self.port}")
        info.setStyleSheet("color: #999; font-size: 10px; margin-top: 4px;")
        layout.addWidget(info)

    def _start_server(self):
        #Start server socket (driver side)
        def server_thread():
            try:
                print(f"[Chat] Driver starting server on port {self.port}")
                self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM) #opening TCP socked
                self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1) #allows reusing of the port quickly if the program restarts
                self.server_socket.bind(('0.0.0.0', self.port)) #listen to all network interfaces. "ready to accept connections on this port"
                self.server_socket.listen(1) #puts socket in listening mode. max number of queued pending connections
                self.signals.connection_status.emit("Waiting for passenger to connect...") #log to console to confirm server is now listening
                print(f"[Chat] Driver listening on port {self.port}")

                self.running = True
                self.server_socket.settimeout(1.0)  # Allow checking self.running

                while self.running: #while connection is running
                    try:
                        conn, addr = self.server_socket.accept() #server actually connects to server
                        print(f"[Chat] Driver accepted connection from {addr}")
                        self.connection = conn
                        self.signals.connection_status.emit(f"✅ Connected to {addr[0]}")
                        self.signals.enable_send_button.emit(True)
                        self._receive_messages() #to get sent msgs
                        break
                    except socket.timeout: #if it took too long to respond
                        continue #ignore timeout and go back to top of loop and wait
                    except Exception as e: #any other failure 
                        if self.running:
                            print(f"[Chat] Driver accept error: {e}") #show it 
                            self.signals.connection_status.emit(f"Error: {e}") #update the GUI with an error message for the user
                        break #stop the server loop
            except Exception as e: #same here
                print(f"[Chat] Driver server error: {e}")
                self.signals.connection_status.emit(f"Server error: {e}")

        thread = threading.Thread(target=server_thread, daemon=True)
        thread.start()

    def _connect_to_driver(self):
        #Connect to driver's server (passenger side)
        def connect_thread():
            try:
                print(f"[Chat] Passenger connecting to {self.host}:{self.port}")
                self.connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.connection.settimeout(5)  # Timeout for connection attempt only
                self.connection.connect((self.host, self.port))
                self.connection.settimeout(None)  # Remove timeout after connected - use blocking mode
                print(f"[Chat] Passenger connected successfully")
                self.signals.connection_status.emit("✅ Connected to driver")
                self.signals.enable_send_button.emit(True)
                self.running = True
                self._receive_messages()
            except Exception as e:
                print(f"[Chat] Passenger connection failed: {e}")
                self.signals.connection_status.emit(f"Connection failed: {e}")
                QMessageBox.warning(self, "Connection Failed",
                    f"Could not connect to driver:\n{e}\n\nMake sure the driver has opened the chat window first.")

        thread = threading.Thread(target=connect_thread, daemon=True) #creates a new thread that will run connect_thread when it starts
        #daemon=True means the thread is a background thread. when main program closes, so does this thread
        thread.start()

    def _receive_messages(self):
        #receive messages in background thread
        def receive_thread():
            buffer = ""
            print(f"[Chat] {self.role} starting receive loop")
            while self.running and self.connection: #if it's running and coding
                try:
                    data = self.connection.recv(1024).decode('utf-8', errors='ignore')
                    #can received up to 1024. decode = raw bytes -> text, and ignore any errors
                    if not data:
                        print(f"[Chat] {self.role} connection closed by peer")
                        self.signals.connection_status.emit("❌ Connection lost")
                        self.signals.enable_send_button.emit(False)
                        break #stop everything

                    print(f"[Chat] {self.role} received data: {repr(data)}")
                    buffer += data
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        if line.strip():
                            print(f"[Chat] {self.role} processing message: {line.strip()}")
                            self.signals.message_received.emit(line.strip())
                except Exception as e:
                    print(f"[Chat] {self.role} receive error: {e}")
                    if self.running:
                        self.signals.connection_status.emit(f"Error: {e}")
                    break
            print(f"[Chat] {self.role} receive loop ended")

        thread = threading.Thread(target=receive_thread, daemon=True) #creates a new thread that will run connect_thread when it starts
        #daemon=True means the thread is a background thread. when main program closes, so does this thread
        thread.start()

    def _send_message(self):
        #send message to connected peer
        message = self.message_input.text().strip()
        if not message or not self.connection:
            print(f"[Chat] Cannot send - no message or no connection")
            return

        try:
            print(f"[Chat] {self.role} sending: {message}")
            self.connection.sendall((message + '\n').encode('utf-8'))
            self._display_own_message(message)
            self.message_input.clear() #empty the input case after having sent the msg
            print(f"[Chat] {self.role} message sent successfully")
        except Exception as e:
            print(f"[Chat] {self.role} send error: {e}")
            QMessageBox.warning(self, "Send Error", f"Failed to send message:\n{e}")
            self.signals.connection_status.emit("❌ Connection lost")
            self.signals.enable_send_button.emit(False)

    def _display_message(self, message):
        """Display received message (text or media)."""
        role_name = "Passenger" if self.role == "driver" else "Driver"
        print(f"[Chat] {self.role} displaying received message from {role_name}: {message[:100]}...")

        # Try to parse as JSON (media message)
        try:
            data = json.loads(message)
            if isinstance(data, dict) and "type" in data:
                media_type = data["type"]
                filename = data.get("filename", "unknown")
                file_data = data.get("data", "") #text version of the image

                if media_type == "photo" and file_data:
                    # Decode and display image
                    image_data = base64.b64decode(file_data) #converts text back into raw bytes
                    pixmap = QPixmap()
                    pixmap.loadFromData(image_data) #tries to load an image from the bytes data
                    if not pixmap.isNull():
                        # Scale image to max width 300px
                        if pixmap.width() > 300:
                            pixmap = pixmap.scaledToWidth(300, Qt.SmoothTransformation)
                        # Convert to HTML img tag
                        from PyQt5.QtCore import QBuffer, QIODevice
                        buffer = QByteArray() #chunk of bytes in memory
                        buf = QBuffer(buffer) #treats that byte array like a file
                        buf.open(QIODevice.WriteOnly) #open it for writing
                        pixmap.save(buf, "PNG") #save the image in buffer as a PNG format
                        img_base64 = buffer.toBase64().data().decode() #converts PNG bytes into base64 text, then turns it into a regular python string
                        self.chat_display.append(f"<b style='color:#0069d9;'>{role_name}:</b> [Photo: {filename}]<br>"
                                               f"<img src='data:image/png;base64,{img_base64}' />")
                        #this adds image to the chat as HTML
                    else:
                        self.chat_display.append(f"<b style='color:#0069d9;'>{role_name}:</b> 📷 Sent photo: {filename}")
                elif media_type == "video":
                    # Save video to temp and offer download
                    if file_data:
                        self._save_and_display_media(file_data, filename, "video", role_name)
                    else:
                        self.chat_display.append(f"<b style='color:#0069d9;'>{role_name}:</b> 🎥 Sent video: {filename}")
                elif media_type == "voice":
                    # Save voice note to temp and offer playback/download
                    if file_data:
                        self._save_and_display_media(file_data, filename, "voice", role_name)
                    else:
                        self.chat_display.append(f"<b style='color:#0069d9;'>{role_name}:</b> 🎤 Sent voice note: {filename}")
                else:
                    self.chat_display.append(f"<b style='color:#0069d9;'>{role_name}:</b> {message}")

                self.chat_display.moveCursor(QTextCursor.End)
                return
        except json.JSONDecodeError:
            pass  # Not JSON, treat as text message

        # Regular text message
        self.chat_display.append(f"<b style='color:#0069d9;'>{role_name}:</b> {message}")
        self.chat_display.moveCursor(QTextCursor.End) #scroll the chat to the bottom and place the text cursor at the end

    def _save_and_display_media(self, file_data, filename, media_type, sender):
        #Save media file to temp location and display with download button
        try:
            # Decode the file
            decoded_data = base64.b64decode(file_data)

            # Create temp file with unique name
            import time
            temp_file = os.path.join(tempfile.gettempdir(), f"aubus_{int(time.time())}_{filename}")
            with open(temp_file, 'wb') as f:
                f.write(decoded_data)

            # Store file path for later download
            file_id = f"media_{len(self.received_media)}"
            self.received_media[file_id] = temp_file

            # Create a download link in the chat
            icon = "🎥" if media_type == "video" else "🎤"
            size_mb = len(decoded_data) / (1024 * 1024) #1024 * 1024 = approx 1 MB so this basically changes the size to MB units
            #len(decoded_data) is the number of bytes in the data

            self.chat_display.append(
                f"<b style='color:#0069d9;'>{sender}:</b> {icon} Received {media_type}: {filename} "
                f"({size_mb:.2f}MB)<br>" #br is line break in HTML
                f"<a href='#{file_id}' style='color:#670f0f; text-decoration:underline;'>[📥 Click to save]</a>"
            )
            self.chat_display.moveCursor(QTextCursor.End) #scroll the chat to the bottom and place the text cursor at the end

            print(f"[Chat] Saved received {media_type} to: {temp_file}")

        except Exception as e:
            print(f"[Chat] Error saving media: {e}")
            import traceback
            traceback.print_exc() #show the full error text printed by python
            icon = "🎥" if media_type == "video" else "🎤"
            self.chat_display.append(f"<b style='color:#0069d9;'>{sender}:</b> {icon} Sent {media_type}: {filename}")

    def _handle_link_clicked(self, url):
        #Handle clicks on media download links
        url_str = url.toString() #turns it into a string like www.google.com. BUT in this case we're using like #media_12345

        # Check if it's a media download link
        if url_str.startswith('#media_'): #if this is the beginning of the link
            #if yes treat it as a link to download the media
            file_id = url_str[1:] #this is to basically make the id be the same as the link but without the # ^^^^
            #so basically #media_12345 becomes media_12345
            if file_id in self.received_media:
                temp_file = self.received_media[file_id] #this is the temporary path where we previously saved the file

                # Ask user where to save
                suggested_name = os.path.basename(temp_file).replace(f"aubus_{int(os.path.getmtime(temp_file))}_", "") #so the user sees a clean name of (photo.png) instead of the whole thing
                save_path, _ = QFileDialog.getSaveFileName( #opens a "Save as" Dialog
                    self,
                    "Save Media File",
                    suggested_name,
                    "All Files (*)"
                )

                if save_path:
                    try:
                        import shutil
                        shutil.copy2(temp_file, save_path) #copies the file from the temp folder to the user chosen folder.
                        QMessageBox.information(self, "Saved", f"File saved to:\n{save_path}") #show "saved" message
                    except Exception as e: #if anything failed, show error message
                        QMessageBox.warning(self, "Save Error", f"Failed to save file:\n{e}")

    def _display_own_message(self, message):
        #Display sent message
        self.chat_display.append(f"<b style='color:#28a745;'>You:</b> {message}")
        self.chat_display.moveCursor(QTextCursor.End) #move to bottom of page where last message was sent

    def _update_status(self, status):
        #update connection status label (connected to passenger etc)
        self.status_label.setText(status)

    def _enable_controls(self, enabled):
        #enable or disable all input controls
        #enabled is a boolean
        self.send_btn.setEnabled(enabled)
        self.photo_btn.setEnabled(enabled)
        self.video_btn.setEnabled(enabled)
        self.voice_btn.setEnabled(enabled)

    def _send_photo(self):
        #send a photo file
        file_path, _ = QFileDialog.getOpenFileName( #gets a dialog to find photos saved on the laptop
            self,
            "Select Photo",
            "",
            "Image Files (*.png *.jpg *.jpeg *.gif *.bmp);;All Files (*)" #allowed extensions of image files. cannot upload a .py as a photo
        )
        if file_path: #if there's a path found, photo exists, send it.
            self._send_file(file_path, "photo")

    def _send_video(self):
        #send a video file. same as photo but for different extensions
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video",
            "",
            "Video Files (*.mp4 *.avi *.mov *.mkv *.webm);;All Files (*)" #allowed video extensions (*= any name as long as this is the extension)
        )
        if file_path:
            self._send_file(file_path, "video")

    def _send_voice(self):
        #record and send a voice note
        if not self.recording:
            # Start recording
            self._start_recording()
        else:
            # Stop recording and send
            self._stop_recording_and_send()

    def _start_recording(self):
        #start audio recording
        try:
            # Create temp file for recording
            self.temp_audio_file = tempfile.mktemp(suffix=".wav") #create temporary file name with .wav extension

            # Configure audio settings (use simple approach without quality enum)
            settings = QAudioEncoderSettings() #tells audio recorder how to encode the sound
            settings.setCodec("audio/pcm") #uncompressed pcm audio

            self.audio_recorder.setEncodingSettings(settings) #sets the encoding settings
            self.audio_recorder.setOutputLocation(QUrl.fromLocalFile(self.temp_audio_file)) #stores the audio into the temporary file for now so we can store it in server to attach to a message

            # Start recording
            self.audio_recorder.record()
            self.recording = True

            # Update button
            self.voice_btn.setText("⏹️ Stop & Send")
            self.voice_btn.setStyleSheet("QPushButton { background-color: #dc3545; color: white; border-radius: 8px; padding: 8px 12px; font-size: 11pt; }")

            print(f"[Chat] Started recording to {self.temp_audio_file}")

        except Exception as e: #anything fails
            print(f"[Chat] Recording error: {e}")
            import traceback
            traceback.print_exc() #show the full error text printed by python
            QMessageBox.warning(self, "Recording Error", f"Failed to start recording:\n{e}")
            self.recording = False

    def _stop_recording_and_send(self):
        #stop recording and send the audio file
        try:
            self.audio_recorder.stop()
            self.recording = False

            # Reset button
            self.voice_btn.setText("🎤 Voice Note")
            self.voice_btn.setStyleSheet("QPushButton { background-color: #670f0f; color: white; border-radius: 8px; padding: 8px 12px; font-size: 11pt; }")

            # Wait a moment for file to be written
            import time
            time.sleep(0.2) #wait 0.2 seconds (200 ms)

            # Send the recorded file
            if self.temp_audio_file and os.path.exists(self.temp_audio_file):
                print(f"[Chat] Sending recorded voice note: {self.temp_audio_file}")
                self._send_file(self.temp_audio_file, "voice")

                #clean up temp file after sending
                try:
                    os.remove(self.temp_audio_file)
                except:
                    pass
            else:
                QMessageBox.warning(self, "Recording Error", "Recording file not found.")

        except Exception as e: #failure
            print(f"[Chat] Stop recording error: {e}")
            QMessageBox.warning(self, "Recording Error", f"Failed to send recording:\n{e}")
            self.recording = False
            self.voice_btn.setText("🎤 Voice Note") #not recording anymore. can record again

    def _send_file(self, file_path, file_type):
        #send a file with base64 encoding
        if not file_path or not self.connection: #file doesn't exist/ not connected to server
            return

        try:
            # Check file size (limit to 5MB for now)
            file_size = os.path.getsize(file_path)
            if file_size > 5 * 1024 * 1024:  # 5MB
                QMessageBox.warning(self, "File Too Large",
                    "Please select a file smaller than 5MB.\n\n"
                    f"Selected file size: {file_size / (1024*1024):.2f}MB") #to change it to MBs
                return

            # Read and encode file
            with open(file_path, 'rb') as f:
                file_data = base64.b64encode(f.read()).decode('utf-8') #reads the entire file as bytes
                #converts the bytes into base64 text then convert base64 text into python string

            filename = os.path.basename(file_path) #return name of the file

            # Create message
            message = {
                "type": file_type,
                "filename": filename,
                "data": file_data,
                "size": file_size
            }

            # Send as JSON
            message_str = json.dumps(message) + '\n'
            self.connection.sendall(message_str.encode('utf-8')) #turn into raw bytes

            # Display in chat
            self._display_own_media(file_type, filename, file_data if file_type == "photo" else None, file_size)

        except Exception as e:
            print(f"[Chat] {self.role} send file error: {e}")
            QMessageBox.warning(self, "Send Error", f"Failed to send file:\n{e}")

    def _display_own_media(self, media_type, filename, data=None, file_size=0):
        #display own sent media
        if media_type == "photo" and data:
            # Decode and display image
            image_data = base64.b64decode(data) #converts text back into raw bytes
            pixmap = QPixmap()
            pixmap.loadFromData(image_data) #tries to load an image from the bytes data
            if not pixmap.isNull():
                # Scale image to max width 300px
                if pixmap.width() > 300:
                    pixmap = pixmap.scaledToWidth(300, Qt.SmoothTransformation)
                # Convert to HTML img tag
                byte_array = QByteArray()
                buffer = QByteArray() #will hold the raw pic data
                from PyQt5.QtCore import QBuffer, QIODevice
                buf = QBuffer(buffer) #any data written to buf will go into that
                buf.open(QIODevice.WriteOnly) #opens the buffer in write mode 
                pixmap.save(buf, "PNG")
                img_base64 = buffer.toBase64().data().decode() #converts PNG bytes into base64 text, then turns it into a regular python string
                self.chat_display.append(f"<b style='color:#28a745;'>You:</b> [Photo: {filename}]<br>"
                                       f"<img src='data:image/png;base64,{img_base64}' />") #add to chat
            else:
                self.chat_display.append(f"<b style='color:#28a745;'>You:</b> 📷 Sent photo: {filename}")
        elif media_type == "video":
            size_mb = file_size / (1024 * 1024) #change to MB
            self.chat_display.append(f"<b style='color:#28a745;'>You:</b> 🎥 Sent video: {filename} ({size_mb:.2f}MB)")
        elif media_type == "voice":
            size_mb = file_size / (1024 * 1024)
            self.chat_display.append(f"<b style='color:#28a745;'>You:</b> 🎤 Sent voice note: {filename} ({size_mb:.2f}MB)")
        self.chat_display.moveCursor(QTextCursor.End) #drop to bottom of chat display

    def closeEvent(self, event):
        #Clean up on window close
        self.running = False
        if self.connection:
            try:
                self.connection.close()
            except:
                pass
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        event.accept()

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QTextEdit {
                background-color: white;
                border: 2px solid #670f0f;
                border-radius: 8px;
                padding: 8px;
                font-size: 11pt;
            }
            QLineEdit {
                background-color: white;
                border: 2px solid #670f0f;
                border-radius: 8px;
                padding: 8px;
                font-size: 11pt;
            }
            QLineEdit:focus {
                border: 2px solid #D4AF77;
            }
            QPushButton#sendButton {
                background-color: #670f0f;
                color: white;
                border-radius: 8px;
                padding: 8px 20px;
                font-size: 11pt;
                font-weight: bold;
            }
            QPushButton#sendButton:hover {
                background-color: #8a1414;
            }
            QPushButton#sendButton:disabled {
                background-color: #ccc;
                color: #666;
            }
            QPushButton#mediaButton {
                background-color: #D4AF77;
                color: #2D0A1F;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 10pt;
                font-weight: bold;
            }
            QPushButton#mediaButton:hover {
                background-color: #E0C08A;
            }
            QPushButton#mediaButton:disabled {
                background-color: #ccc;
                color: #666;
            }
        """)


# Test
if __name__ == "__main__":#
    import sys
    app = QApplication(sys.argv)

    # Test as driver
    window = P2PChatWindow("driver_test", role="driver", port=6000)
    window.show()

    sys.exit(app.exec_())