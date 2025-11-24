# driver_setup_page.py
import sys
import socket
from PyQt5.QtCore import Qt, QDate, QRegularExpression, QTime
from PyQt5.QtGui import QRegularExpressionValidator, QIntValidator, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QPushButton, QCheckBox, QLabel, QMessageBox, QSpacerItem,
    QSizePolicy, QFrame, QDateEdit, QScrollArea, QWidget, QTimeEdit
)
from drivers_page import Driver

# Backend config
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 5050

def save_driver_profile(payload: dict) -> bool:
    """
    Send SET_PROFILE command to backend using JSON protocol.
    Now supports weekly schedule (Mon-Fri) with both to/from AUB via 'schedule' and 'schedule_return' dicts.
    """
    import json #convert python dicts into JSON strings
    try:
        #Extracting basic fields from payload dict by getting the value to each key
        username = payload.get("username", "")
        area = payload.get("area", "Beirut")
        schedule = payload.get("schedule")  # TO AUB: dict with weekday times
        schedule_return = payload.get("schedule_return")  # FROM AUB: dict with weekday times
        depart_time = payload.get("depart_time")  # Old: single time (backward compatible)

        if not username: #empty field
            return False #don't send the profile because the username is empty

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s: #creates TCP socket
            #with ensures socket is automatically closed when the block exits
            s.settimeout(10)  # any operation on socket will wait 10 seconds at most before raising a timeout
            s.connect((BACKEND_HOST, BACKEND_PORT)) #connects to backend server at host and port given at the top of the file

            # Receive welcome message
            try:
                welcome_buffer = "" #Start with an empty string to accumulate data from the server.
                s.settimeout(5)  # 5 seconds wait until timeout ONLY for this welcome step
                while "\n" not in welcome_buffer: #Keep receiving data until we see a newline \n meaning end of the welcome line.
                    chunk = s.recv(4096).decode("utf-8", errors="ignore") #Read up to 4096 bytes from the socket, decode as UTF-8, ignore invalid characters.
                    #decoding turns raw bytes into strings. encoding turns strings into raw bytes
                    if not chunk: #if we get empty data
                        print("DEBUG: No welcome data received") #debug message
                        break #exit the loop
                    welcome_buffer += chunk #append received data to the buffer
                print(f"DEBUG: Welcome: {welcome_buffer.split(chr(10), 1)[0] if welcome_buffer else 'EMPTY'}")
                #if welcome buffer is not empty, splits  on newline and takes the first line
                #if welcome buffer is empty, print debug message
            except socket.timeout:
                print("DEBUG: Welcome timeout - continuing anyway") #if waiting for welcome times out: prints debug and continues anyway.
            except Exception as e:
                print(f"DEBUG: Welcome error: {e}") #any other exception: prints error but doesn’t stop the main logic.

            # Send JSON SET_PROFILE command
            car_model_str = payload.get("vehicle_make", "") + " " + payload.get("vehicle_model", "") #car make + model
            car_type_str = str(payload.get("vehicle_year", "")) #converted string
            car_capacity_str = payload.get("capacity_no", "")
            license_plate_str = payload.get("plate", "")

            print(f"DEBUG: Car info from payload - make: {payload.get('vehicle_make')}, model: {payload.get('vehicle_model')}, year: {payload.get('vehicle_year')}, capacity: {payload.get('capacity_no')}, plate: {payload.get('plate')}")
            #raw values from payload
            print(f"DEBUG: Sending - car_model: '{car_model_str}', car_type: '{car_type_str}', car_capacity: '{car_capacity_str}', license_plate: '{license_plate_str}'")
            #final strings that will be sent to server

            request = { #A Python dict representing the message to send:
                "command": "SET_PROFILE", #tells backend what action this is.
                "username": username,
                "area": area,
                "car_model": car_model_str,
                "car_type": car_type_str,
                "car_capacity": car_capacity_str,
                "license_plate": license_plate_str
            }

            # Add schedule
            if schedule:
                request["schedule"] = schedule
                print(f"DEBUG: Using TO AUB schedule: {schedule}")
            elif depart_time:
                request["time"] = depart_time
                print(f"DEBUG: Using old time format: {depart_time}")

            # Add return schedule (FROM AUB)
            if schedule_return:
                request["schedule_return"] = schedule_return
                print(f"DEBUG: Using FROM AUB schedule: {schedule_return}")

            # Check if at least one schedule is provided
            if not schedule and not schedule_return and not depart_time:
                print("ERROR: No schedule provided (neither to_aub nor from_aub)")
                return False

            json_str = json.dumps(request) + "\n" #convert the dict to a JSON string and add newline at the end (protocol uses newline as message terminator).
            s.sendall(json_str.encode("utf-8")) #send the UTF-8 encoded JSON over the socket. (encode = text -> raw bytes)
            print(f"DEBUG: Sent: {json_str.strip()}") #Debug print shows what was sent (without the newline hence .strip())

            # Small delay to ensure server processes the request
            import time
            time.sleep(0.1) #wait 0.1 seconds

            # Receive JSON response with longer timeout
            response_buffer = "" #will accumulate responose data
            s.settimeout(10)  # 10 seconds for response
            max_attempts = 5 #will try reading at most 5 times
            attempt = 0 #current attempt counter

            while "\n" not in response_buffer and attempt < max_attempts: #this enters a loop with retrials
                #only stops when we see a newline \n in the response buffer or when we've reached max attempts
                try:
                    chunk = s.recv(4096).decode("utf-8", errors="ignore") #Read up to 4096 bytes, decode as UTF-8., ignore any errors
                    if not chunk: #if nothing came
                        print(f"DEBUG: No data on attempt {attempt + 1}") #print debug message
                        attempt += 1 #add attempt counter
                        time.sleep(0.2) #wait 0.2 seconds
                        continue #try again
                    response_buffer += chunk #add data to the response buffer
                    print(f"DEBUG: Received {len(chunk)} bytes") #print how many bytes we got 
                except socket.timeout: # if there's a timeout
                    print(f"DEBUG: Timeout on attempt {attempt + 1}") # print debug message
                    attempt += 1 #increment attempt
                    continue #keep trying

            if not response_buffer.strip(): #if the response buffer is empty or only whitespace -> print error and return False.
                print("ERROR: Empty response from server")
                return False

            response_data = response_buffer.split("\n", 1)[0].strip() #take only the first line (before the first newline). and remove spaces around it
            print(f"DEBUG: Received: {response_data}") #print the raw response line

            if not response_data: #if that line is empty → error and return False.
                print("ERROR: Response data is empty after split")
                return False

            response = json.loads(response_data) #parse JSON string into a Python dict.
            return response.get("status") == "success" #so the function returns True only if the server replied with a JSON containing "status": "success".

    except Exception as e: #if anything goes wrong in the whole try block, print a message with the error.
        print(f"Error saving driver profile: {e}")
        import traceback
        traceback.print_exc() #shows full stack trace (for debugging). A detailed report Python writes for errors
        return False #signal failure


class DriverSetupDialog(QDialog):
    def __init__(self, username, parent=None):
        super().__init__(parent)
        self.username = username
        self.setWindowTitle("Set up Driver Account | AUBus")
        self.setMinimumSize(550, 700)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._build_ui()
        self._apply_styles()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(0)

        # Make the dialog scrollable
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) #no horizontal scroll bar
        scroll.setStyleSheet("QScrollArea { border: none; background: #6B0F2A; }")

        scroll_content = QWidget()
        center = QVBoxLayout(scroll_content)
        scroll_content.setStyleSheet("background: #fff5f5;")
        center.setSpacing(0)
        center.setContentsMargins(0, 0, 0, 0)
        center.addSpacerItem(QSpacerItem(0, 10, QSizePolicy.Minimum, QSizePolicy.Expanding))

        card = QFrame()
        card.setObjectName("card")
        card.setMinimumWidth(400)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(14)

        # Logo (smaller for compact layout)
        self.logo_img = QLabel()
        pix = QPixmap("aub_logo.png").scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.logo_img.setPixmap(pix)
        self.logo_img.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.logo_img, 0, Qt.AlignHCenter)

        # Title
        title = QLabel("Become a Driver")
        title.setObjectName("logo")
        title.setAlignment(Qt.AlignCenter)
        subtitle = QLabel("Provide your license and vehicle details")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)

        # ----- Form -----
        # create Inputs
        self.full_name = QLineEdit() #box we can input in
        self.full_name.setPlaceholderText("Your full legal name") #default text we write over

        self.license_no = QLineEdit()
        self.license_no.setPlaceholderText("License number")
        lic_rx = QRegularExpression(r"^[A-Za-z0-9\-]{5,20}$") #formatting. r means it's a raw string
        #^signals start of the string. $ signals the end of it
        #A-Z is uppercase letters. a-z is lowercase letters 0-9 is digits
        #\- a hyphen - (the \ is so it's not read as a range)
        #{5-20} is the minimum size that is allowed. between 5 to 20 characters
        self.license_no.setValidator(QRegularExpressionValidator(lic_rx, self)) #set lic_rx as the valid format for license_no

        self.capacity_no = QLineEdit()
        self.capacity_no.setPlaceholderText("Car capacity")
        cap_rx = QRegularExpression(r"^[1-9][0-9]?$")  # 1-99
        self.capacity_no.setValidator(QRegularExpressionValidator(cap_rx, self))

        self.license_issue = QDateEdit()
        self.license_issue.setCalendarPopup(True)
        self.license_issue.setDisplayFormat("yyyy-MM-dd")
        self.license_issue.setDate(QDate.currentDate().addYears(-1)) #remove 1 year for the license issue default

        self.license_expiry = QDateEdit() #can only hold dates
        self.license_expiry.setCalendarPopup(True) #to get a calendar when clicking on the box
        self.license_expiry.setDisplayFormat("yyyy-MM-dd") #year, month, day format
        self.license_expiry.setDate(QDate.currentDate().addYears(3)) #add 3 years for the expiry default

        self.vehicle_make = QLineEdit()
        self.vehicle_make.setPlaceholderText("e.g., Toyota")

        self.vehicle_model = QLineEdit()
        self.vehicle_model.setPlaceholderText("e.g., Corolla")

        self.vehicle_year = QLineEdit()
        self.vehicle_year.setPlaceholderText("e.g., 2018")
        self.vehicle_year.setValidator(QIntValidator(1985, QDate.currentDate().year()+1, self)) #minimum and maximum years for vehicle_year (1985 to current_year +1)

        self.vehicle_color = QLineEdit()
        self.vehicle_color.setPlaceholderText("e.g., White")

        self.plate = QLineEdit()
        self.plate.setPlaceholderText("Plate number")

        self.insurer = QLineEdit()
        self.insurer.setPlaceholderText("Insurance provider")

        # Driver-specific fields for backend
        self.driver_area = QLineEdit()
        self.driver_area.setPlaceholderText("e.g., Hamra, Verdun, Achrafieh")

        # Weekly schedule: 5 days (Mon-Fri) with separate TO and FROM AUB time pickers
        self.schedule_widgets = {}
        self.schedule_return_widgets = {}
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        for day in days:
            # TO AUB schedule
            checkbox_to = QCheckBox(f"{day}")
            checkbox_to.setChecked(True)  # Default: available
            time_edit_to = QTimeEdit()
            time_edit_to.setDisplayFormat("HH:mm")
            time_edit_to.setTime(QTime(8, 0))  # Default time 8:00
            time_edit_to.setEnabled(True)
            # Connect checkbox to enable/disable time picker
            checkbox_to.toggled.connect(lambda checked, te=time_edit_to: te.setEnabled(checked))
            self.schedule_widgets[day] = {"checkbox": checkbox_to, "time": time_edit_to}

            # FROM AUB schedule
            checkbox_from = QCheckBox(f"{day}")
            checkbox_from.setChecked(True)  # Default: available
            time_edit_from = QTimeEdit()
            time_edit_from.setDisplayFormat("HH:mm")
            time_edit_from.setTime(QTime(17, 0))  # Default time (5 PM)
            time_edit_from.setEnabled(True)
            # Connect checkbox to enable/disable time picker
            checkbox_from.toggled.connect(lambda checked, te=time_edit_from: te.setEnabled(checked))
            self.schedule_return_widgets[day] = {"checkbox": checkbox_from, "time": time_edit_from}

        self.declare = QCheckBox("I confirm the information provided is accurate")

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setFormAlignment(Qt.AlignTop)
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(8)   # compact spacing for small screens

        # ---- Full Name ----
        form.addRow("Full Name", self.full_name) #add a row to the form for left column: "full name" and right column the input for the name (the widget full_name)

        # ---- License Number ----
        form.addRow("License Number", self.license_no)

        # ---- License Dates Side-by-Side ----
        license_row = QHBoxLayout()
        license_row.setSpacing(20) #space between the elements inside the layout
        license_row.setContentsMargins(0, 0, 0, 0) #space between the layout and its parent
        license_row.addWidget(self.license_issue, 1) #the one is addStretch aka empty gap
        license_row.addWidget(self.license_expiry, 1)
        form.addRow("License Dates (Issue / Expiry)", license_row) #because they are next to each other

        # ---- Vehicle Make + Model Combined ----
        vehicle_row = QHBoxLayout()
        license_row.setSpacing(20)
        license_row.setContentsMargins(0, 0, 0, 0)
        vehicle_row.addWidget(self.vehicle_make, 1)
        vehicle_row.addWidget(self.vehicle_model, 1)
        form.addRow("Vehicle Make & Model", vehicle_row)

        # ---- Year + Color Combined ----
        description_row = QHBoxLayout()
        vehicle_row.setSpacing(20)
        vehicle_row.setContentsMargins(0, 0, 0, 0)
        description_row.addWidget(self.vehicle_color, 1)
        description_row.addWidget(self.vehicle_year, 1)
        form.addRow("Vehicle Year & Color", description_row)

        # --- Car Capacity ---
        form.addRow("Capacity", self.capacity_no)
        
        # ---- Plate ----
        form.addRow("Plate Number", self.plate)

        # ---- Insurance Provider Only ----
        form.addRow("Insurance Provider", self.insurer)

        # ---- Driver Area ----
        form.addRow("Pickup Area", self.driver_area)

        card_layout.addLayout(form) #add the form to the whole window layout
        card_layout.addSpacing(12)

        # ---- Weekly Schedule (Mon-Fri) - Two sections: TO AUB and FROM AUB ----
        schedule_title = QLabel("<b>Weekly Schedule</b>")
        schedule_title.setStyleSheet("color: #670f0f; font-size: 12pt; margin-top: 8px;")
        schedule_title.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(schedule_title)

        # Create grid layout for schedules
        schedule_grid = QHBoxLayout()
        schedule_grid.setSpacing(16)

        # TO AUB column
        to_aub_frame = QFrame()
        to_aub_frame.setStyleSheet("QFrame { background: #fff5f5; border: 2px solid #9D3D56; border-radius: 8px; padding: 12px; }")
        to_aub_layout = QVBoxLayout(to_aub_frame)
        to_aub_layout.setSpacing(8)

        to_label = QLabel("To AUB →")
        to_label.setStyleSheet("color: #670f0f; font-weight: bold; font-size: 11pt;")
        to_label.setAlignment(Qt.AlignCenter)
        to_aub_layout.addWidget(to_label)

        for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]:
            widgets = self.schedule_widgets[day] #eaach day has a widget for itself (small box)
            day_row = QHBoxLayout()
            day_row.setSpacing(8) #space between widgets
            short_label = day[:3]  # Mon, Tue, Wed, etc.
            widgets["checkbox"].setText(short_label)
            widgets["time"].setMaximumWidth(80)
            widgets["time"].setMinimumHeight(28)
            day_row.addWidget(widgets["checkbox"])
            day_row.addWidget(widgets["time"])
            day_row.addStretch()
            to_aub_layout.addLayout(day_row)

        schedule_grid.addWidget(to_aub_frame)

        # FROM AUB column
        from_aub_frame = QFrame()
        from_aub_frame.setStyleSheet("QFrame { background: #fff5f5; border: 2px solid #9D3D56; border-radius: 8px; padding: 12px; }")
        from_aub_layout = QVBoxLayout(from_aub_frame)
        from_aub_layout.setSpacing(8)

        from_label = QLabel("← From AUB")
        from_label.setStyleSheet("color: #670f0f; font-weight: bold; font-size: 11pt;")
        from_label.setAlignment(Qt.AlignCenter)
        from_aub_layout.addWidget(from_label)

        for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]: #same thing but for leaving schedule
            widgets = self.schedule_return_widgets[day]
            day_row = QHBoxLayout()
            day_row.setSpacing(8)
            short_label = day[:3]  # Mon, Tue, Wed, etc.
            widgets["checkbox"].setText(short_label)
            widgets["time"].setMaximumWidth(80)
            widgets["time"].setMinimumHeight(28)
            day_row.addWidget(widgets["checkbox"])
            day_row.addWidget(widgets["time"])
            day_row.addStretch()
            from_aub_layout.addLayout(day_row)

        schedule_grid.addWidget(from_aub_frame)
        card_layout.addLayout(schedule_grid)
        card_layout.addSpacing(12)

        # Declaration row
        dec_row = QHBoxLayout()
        dec_row.addWidget(self.declare) #"I declare info is correct"
        dec_row.addStretch(1)
        card_layout.addLayout(dec_row)

        # Submit
        self.submit = QPushButton("Activate Driver Account")
        self.submit.setObjectName("primary")
        self.submit.setDefault(True) #default button for the window. when enter/return is clicked, this button is triggered
        self.submit.setCursor(Qt.PointingHandCursor) #cursor changes to pointing hand symbol when we are hovering over the submit button
        self.submit.setFixedHeight(44) #has a fixed height of 44
        card_layout.addWidget(self.submit)

        # Divider + back
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine) #line between the create account button and widget below ("Changed your mind?")
        divider.setObjectName("divider")
        card_layout.addWidget(divider)

        back_row = QHBoxLayout()
        back_row.setSpacing(6)
        tip = QLabel("Changed your mind?")
        back_btn = QPushButton("Back to app")
        back_btn.setFlat(True) #no borders, no background
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.setObjectName("linkLike")
        back_row.addStretch(1)
        back_row.addWidget(tip)
        back_row.addWidget(back_btn)
        back_row.addStretch(1)
        card_layout.addLayout(back_row)

        center.addWidget(card, 0, Qt.AlignHCenter)
        center.addSpacerItem(QSpacerItem(0, 10, QSizePolicy.Minimum, QSizePolicy.Expanding)) #adds empty gap to the layout
        #empty gap: base size: width=0, height=32, take only minimum width it needs, take as much vertical space as needed when the window grows

        scroll.setWidget(scroll_content)
        outer.addWidget(scroll)

        # Events
        self.submit.clicked.connect(self._on_submit) #run the function _on_submit when the submit below button is clicked
        back_btn.clicked.connect(self.reject) #close the window and mark is as rejected when the back button is clicked

    def _on_submit(self):
        # Basic validation
        name = self.full_name.text().strip() #.text() is return the string and .strip() is remove and space or tabs before or after the text input
        if not name: #empty field for name
            return self._warn("Missing name", "Please enter your full legal name.") #print error message

        cap = self.capacity_no.text().strip()
        if not cap or not self._is_valid(self.capacity_no): #check if empty or if not a valid format
            return self._warn("Car capacity", "Please enter a valid car capacity (1-20 alphanumerics).") #print error message
        
        lic = self.license_no.text().strip()
        if not lic or not self._is_valid(self.license_no):
            return self._warn("License number", "Please enter a valid license number (5-20 alphanumerics/dashes).")

        issue = self.license_issue.date() #format it as a date
        expiry = self.license_expiry.date()
        if issue > QDate.currentDate(): #if input of the license issued is after the current day show an error
            return self._warn("Issue date", "Issue date cannot be in the future.")
        if expiry <= QDate.currentDate(): #if license already expired show an error
            return self._warn("Expiry date", "Your license must be valid in the future.")
        if expiry <= issue: #if it's been issued before expire show an error
            return self._warn("License dates", "Expiry date must be after the issue date.")

        vmake = self.vehicle_make.text().strip()
        vmodel = self.vehicle_model.text().strip()
        vyear_txt = self.vehicle_year.text().strip()
        vcolor = self.vehicle_color.text().strip()
        plate = self.plate.text().strip()

        if not vmake: #empty field
            return self._warn("Vehicle make", "Please enter your vehicle make.")
        if not vmodel: #empty field
            return self._warn("Vehicle model", "Please enter your vehicle model.")
        if not vyear_txt: #empty field
            return self._warn("Vehicle year", "Please enter your vehicle year.")
        if not vcolor: #empty field
            return self._warn("Vehicle color", "Please enter your vehicle color.")
        if not plate or not self._is_valid(self.plate): #empty field or not a valid format
            return self._warn("Plate number", "Please enter a valid plate number (4–12 chars).")

        # Vehicle year range check (validator already limits, this double-checks)
        try:
            vyear = int(vyear_txt) #try to convert into an integer the string of vehicle_year from the input
        except ValueError: #catches the error when value isn't right (e.g. "abcd") and shows an error message
            return self._warn("Vehicle year", "Vehicle year must be a number.")
        current_year = QDate.currentDate().year()
        if vyear < 1985 or vyear > current_year + 1: #makes sure vehicle year is valid and matches format
            return self._warn("Vehicle year", f"Vehicle year must be between 1985 and {current_year + 1}.")


        #declaration
        if not self.declare.isChecked(): #if the "declare info is true" button isn't checked show an error
            return self._warn("Declaration", "You must confirm the information is accurate.")

        # Get driver-specific fields
        area = self.driver_area.text().strip()
        if not area: #area field is empty
            return self._warn("Pickup Area", "Please enter your pickup area.")


        # Build weekly schedules for TO and FROM AUB
        # For each weekday, store either the selected time ("HH:mm") if enabled
        # or "off" if the checkbox is not checked. Also track if at least one day is enabled for each direction

        #TO AUB
        schedule = {}
        any_day_enabled_to = False
        for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]:
            widgets = self.schedule_widgets[day]
            if widgets["checkbox"].isChecked(): #if checked
                schedule[day] = widgets["time"].time().toString("HH:mm") #save day option
                any_day_enabled_to = True #at least one day is active
            else:
                schedule[day] = "off"

        #FROM AUB
        schedule_return = {}
        any_day_enabled_from = False
        for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]:
            widgets = self.schedule_return_widgets[day]
            if widgets["checkbox"].isChecked(): #if checked
                schedule_return[day] = widgets["time"].time().toString("HH:mm") #save day option
                any_day_enabled_from = True #at least one day is active
            else:
                schedule_return[day] = "off"

        # Validate: at least one day must be enabled in either direction
        if not any_day_enabled_to and not any_day_enabled_from:
            return self._warn("Schedule", "You must be available at least one day per week in at least one direction (To or From AUB).")

        payload = { #dict holding the data of the driver
            "username": self.username,
            "area": area,
            "schedule": schedule,  # TO AUB schedule
            "schedule_return": schedule_return,  # FROM AUB schedule
            "full_name": name,
            "license_no": lic,
            "capacity_no": cap,
            "license_issue": issue.toString("yyyy-MM-dd"), #changed the license issue of format date to a string of this form
            "license_expiry": expiry.toString("yyyy-MM-dd"),
            "vehicle_make": vmake,
            "vehicle_model": vmodel,
            "vehicle_year": vyear,
            "vehicle_color": vcolor,
            "plate": plate,
            "insurer": self.insurer.text().strip(),
            "remember_driver_mode": True, #app should remember that the user selected driver mode
        }

        self.submit.setEnabled(False) #can't click submit button
        self.submit.setText("Saving…")
        QApplication.processEvents() #process any changes in inputs and wtv

        ok = save_driver_profile(payload) #run the function to save the driver info into the database

        self.submit.setEnabled(True) #can now click on submit button
        self.submit.setText("Activate Driver Account") #text on the submit button

        if ok: #if saved
            QMessageBox.information(self, "Driver mode enabled",
                                    "Your driver profile is saved and your account is now in Driver mode.")
            self.accept() #close dialog and mark as accepted, profile is saved
        else: #if save failed show error
            self._warn("Save failed", "Could not save your driver profile. Please try again.")

    def _is_valid(self, line_edit: QLineEdit) -> bool: #function to check if the formats match
        v = line_edit.validator() #asks the input for its validator setValidator
        if v is None: #checks if this line edit has a validator
            return True #keep valid and move on
        text = line_edit.text() #get the current text of the input
        st = v.validate(text, 0)[0] #runs the validator and returns only the state of it (acceptable or not)
        #first argument is text we want to check and second argument is the position of the cursor
        return st == QRegularExpressionValidator.Acceptable #compare the state to if it's acceptable
        #if state unacceptable -> return false -> input is not valid

    def _warn(self, title, msg): #warning message format
        QMessageBox.warning(self, title, msg)

    def _apply_styles(self): #styling of the widgets based on their type (QWidget, QLabel)
        #if there r multiple elements of the same type that we want to style differently, we use their setObjectName QType#ObjectName
        #example QLabel#logo for the title label only (which has a stored obkectName of "logo")
        #background is bacground color (between the element and its border. aka the padding). color is the color of the element itself
        #font-family means to try every font and use the first one that the user's device has and supports
        self.setStyleSheet("""
        QWidget {
            background: #670f0f;
            color: #E6E6E6;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", "Liberation Sans", sans-serif;
            font-size: 14px;
        }
        QFrame#card {
            background: #670f0f;
            border: none;
        }
        QLabel#logo {
            font-size: 24px;
            font-weight: 700;
            letter-spacing: 0.3px;
            margin-bottom: 2px;
            color: #FFFFFF;
        }
        QLabel#subtitle { color: #E6D5E0; margin-bottom: 10px; }
        QLineEdit, QDateEdit, QComboBox, QTimeEdit {
            background: transparent;
            border: 1px solid #9D3D56;
            border-radius: 6px;
            padding: 6px 8px;
            min-height: 28px;
            margin: 2px 0px;
            selection-background-color: #D4AF77;
            selection-color: #2D0A1F;
            font-size: 12px;
        }


        QLineEdit:focus, QDateEdit:focus, QComboBox:focus, QTimeEdit:focus {
            border: 2px solid #E8D7C3;
            background: transparent;
        }
        QPushButton#primary {
            background: #D4AF77;
            border: none;
            border-radius: 10px;
            padding: 10px 14px;
            font-weight: 600;
            color: #2D0A1F;
        }
        QPushButton#primary:hover { background: #E0C08A; }
        QPushButton#primary:pressed { background: #C8A882; }
        QPushButton#primary:disabled { background: #2A2A2A; color: #7A7A7A; }
        QPushButton#linkLike {
            color: #E8D7C3;
            text-decoration: underline;
            border: none;
            padding: 4px 6px;
        }
        QPushButton#linkLike:hover { color: #F4E4D7; }
        QCheckBox { spacing: 6px; }
        QFrame#divider { background: #9D3D56; min-height: 1px; }
        """)


#test
if __name__ == "__main__":
    app = QApplication(sys.argv)

    setup = DriverSetupDialog("test_driver")
    if setup.exec_() == QDialog.Accepted:
        win = Driver("test_driver")
        win.show()
        sys.exit(app.exec_())
    else:
        sys.exit(0)

