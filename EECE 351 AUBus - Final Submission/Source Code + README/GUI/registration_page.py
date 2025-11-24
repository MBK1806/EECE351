import sys
import os
import re
from PyQt5.QtCore import Qt, QRegularExpression, pyqtSignal
from PyQt5.QtGui import QRegularExpressionValidator, QPixmap, QFont
from PyQt5.QtWidgets import (
    QApplication, QDialog, QLabel, QLineEdit, QPushButton, QFormLayout, QHBoxLayout,
    QVBoxLayout, QWidget, QMessageBox, QCheckBox, QFrame, QScrollArea, QTextEdit
)
import backend_client

# ---- Regex ----
EMAIL_RE   = re.compile(r"^[A-Za-z0-9._%+-]+(@mail)+\.(aub)+\.(edu)$") #email only accepts format where first part is letters/number upper/lower case + @mail.aub.edu
USERNAME_RX = QRegularExpression(r"^[A-Za-z0-9_]{3,20}$") #username has be between 3 and 20 characters. uppercase/lowercase + numbers + _
NAME_RX     = QRegularExpression(r"^[A-Za-z][A-Za-z\s]{1,50}$")


class TermsWidget(QDialog): #terms and conditions widget.
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Terms and Condition")
        self.setModal(True)
        self.setMinimumSize(600, 600)

        layout = QVBoxLayout()

        title = QLabel("Terms & Conditions: ")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont("Arial", 14, QFont.Bold)) #choosing the font of the text and making it bold, size:14
        title.setStyleSheet("color: white; margin: 12px;")
        layout.addWidget(title)

        # Scrollable help content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        content_layout = QVBoxLayout()

        terms_text = QTextEdit()
        terms_text.setReadOnly(True)
        terms_text.setStyleSheet(
            "QTextEdit { background-color: #6B0F2A; border: 3px solid #670f0f; "
            "border-radius: 12px; font-size: 10pt; padding: 10px; }"
        )

    #html format
        terms_content = """
  <h1>Terms & Conditions</h1>
  <section lang="en" aria-labelledby="en-title">
    <p>By creating an account or using the App, you agree to these Terms.</p>
    <ul>
      <li><strong>Info visibility.</strong> Your profile details (name, photo, rating, trip info, and other data you submit) may be visible to other users in the App.</li>
      <li><strong>Accuracy & honesty.</strong> You must provide true, accurate, and current information at all times. Fake, invalid, or misleading documents are strictly prohibited.</li>
      <li><strong>Insurance required.</strong> You are solely responsible for obtaining and maintaining all required insurance for yourself and your vehicle.</li>
      <li><strong>Accountability for incidents.</strong> The App is a neutral marketplace, not a transportation provider or insurer.</li>
      <li><strong>Compliance.</strong> Follow all applicable laws and any App policies.</li>
      <li><strong>Suspension.</strong> We may suspend or terminate accounts that violate these Terms or applicable law.</li>
      <li><strong>Limitation of liability.</strong> To the maximum extent permitted by law, the App and its operators are not liable for accidents, injuries, or disputes between users.</li>
      <li><strong>Updates.</strong> Continued use after changes means you accept the updated Terms.</li>
    </ul>
  </section>
"""
        terms_text.setHtml(terms_content) #makes it accept the Html format. Html file.
        content_layout.addWidget(terms_text)
        content_widget.setLayout(content_layout)
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)

        close_btn = QPushButton("Close") #button to be clicked
        close_btn.setStyleSheet(
            "QPushButton { background-color: #D4AF77; color:#2D0A1F; font-weight:600; border-radius: 12px; "
            "padding: 10px 30px; font-size: 12pt; }"
        )
        close_btn.clicked.connect(self.accept) #when clicked, emits a signal -> close the dialog as accepted
        #self.accept method is included in QDialog
        layout.addWidget(close_btn, alignment=Qt.AlignCenter)

        self.setLayout(layout)


class RegistrationDialog(QDialog):
    submitted = pyqtSignal(dict) #defining a custom PyQt signal that will emit a dict. we're calling that signal submitted (sends a dictionary as data)

    def __init__(self, parent=None):
        super().__init__(parent)
        #When creating my custom widget, also properly initialize the QWidget part of it, and give it the same parent
        self.setWindowTitle("Create Account | AUBus") #title at the very very top
        self.setMinimumSize(550, 850)
        self.setAttribute(Qt.WA_StyledBackground, True) #css stylesheet

        self.logo_img = QLabel()
        self.logo_img.setObjectName("logoImage")
        pix = QPixmap("aub_logo.png").scaled(150, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.logo_img.setPixmap(pix)
        self.logo_img.setAlignment(Qt.AlignCenter)

        # ===== Title =====
        title = QLabel("Create an account")
        title.setObjectName("logo")
        title.setAlignment(Qt.AlignCenter)

        subtitle = QLabel("Join AUBus.")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)

        # ===== Fields =====
        self.name = QLineEdit()
        self.name.setPlaceholderText("Full Name")
        self.name.setValidator(QRegularExpressionValidator(NAME_RX)) #set the thing that validates the name (value that is allowed) follow the format of NAME_RX

        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")
        self.username.setValidator(QRegularExpressionValidator(USERNAME_RX))

        self.email = QLineEdit()
        self.email.setPlaceholderText("you@example.com")

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Password (min 8)")

        self.confirm  = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.Password)
        self.confirm.setPlaceholderText("Confirm Password")

        # toggles. two buttons 
        self.toggle_pw  = QPushButton("Show")   #one to show/hide the password
        self.toggle_pw.setCheckable(True)
        self.toggle_pw.setObjectName("toggle")

        self.toggle_cpw = QPushButton("Show") #one to show/hide the password in confirm password
        self.toggle_cpw.setCheckable(True)
        self.toggle_cpw.setObjectName("toggle") #both are styled the same

        pw_row = QHBoxLayout()
        pw_row.setSpacing(6) #space between the widgets inside of the layout
        pw_row.addWidget(self.password)
        pw_row.addWidget(self.toggle_pw)

        pw_wrap = QWidget()
        pw_wrap.setLayout(pw_row)

        cpw_row = QHBoxLayout()
        cpw_row.setSpacing(6)
        cpw_row.addWidget(self.confirm)
        cpw_row.addWidget(self.toggle_cpw)

        cpw_wrap = QWidget()
        cpw_wrap.setLayout(cpw_row)

        # ===== Validation Error Labels =====
        def err(text):
            lab = QLabel(text) #create a label showing the text that will be defined below
            lab.setStyleSheet("color:#FFD9D9; font-size:12px;")
            lab.hide() #not visible from the beginning
            return lab
        
        #error labels -> error prints this
        self.err_name  = err("Name must be 2-50 letters/spaces.")
        self.err_user  = err("Username must be 3-20 characters (letters, digits, underscore).")
        self.err_email = err("Invalid email format.")
        self.err_pw    = err("Password must be at least 8 characters.")
        self.err_match = err("Passwords do not match.")

        # ===== Form Layout =====
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter) # | means combine both of these together. it's aligned to the right and vertically centered
        form.setFormAlignment(Qt.AlignHCenter | Qt.AlignTop)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(6)
        form.setContentsMargins(0, 0, 0, 0)

        form.addRow("Name", self.name) #left label is "name"
        form.addRow("", self.err_name) #left label is empty. right label is the error message to make it indented and aligned with the password input

        form.addRow("Username", self.username)
        form.addRow("", self.err_user)

        form.addRow("Email", self.email)
        form.addRow("", self.err_email)

        form.addRow("Password", pw_wrap) #left label is "password"
        form.addRow("", self.err_pw) #left label is empty. right label is the error message to make it indented and aligned with the password input

        form.addRow("Confirm Password", cpw_wrap)
        form.addRow("", self.err_match)

        # ===== Terms & Conditions Row =====
        terms_row = QHBoxLayout() #terms checkbox + the terms link which will open the terms dialog should look like one same single sentence
        self.terms = QCheckBox("I agree to the")
        self.err_terms = err("You must agree to continue.") #error
        terms_row.addWidget(self.terms) #error is not added to terms_row because it should be under them and this is a horizontal layout

        self.terms_link = QLabel( #making the terms & conditions a link that opens the TermsWidget Dialog
            '<a href="#terms" style="color:#D4AF77; text-decoration: underline;">Terms & Conditions</a>'
        ) #<a href=....> is the html format for making a link
        self.terms_link.setTextFormat(Qt.RichText) #the text is HTML text not just plain text it has <a> <h1> <p> etc
        self.terms_link.setTextInteractionFlags(Qt.TextBrowserInteraction) #means links can be clicked and the cursor will change on hover. behaves similar to a text browser
        self.terms_link.setOpenExternalLinks(False) #do not automatically open it on browser links, we control what the link does like that
        self.terms_link.linkActivated.connect(self._show_terms_popup) #when the link is clcked, it runs the function _show_terms_popup defined later
        terms_row.addWidget(self.terms_link)
        terms_row.addStretch() #adds flexible empty space into a layout
        form.addRow("", terms_row)
        form.addRow("", self.err_terms)

        # ===== Buttons =====
        self.submit_btn = QPushButton("Create Account")
        self.submit_btn.setObjectName("primary")
        self.submit_btn.setEnabled(False)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("primary")

        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.submit_btn)

        # ===== Card Layout =====
        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 24, 24, 16) #space between borders of the layout and borders of its parent widget here window
        cl.setSpacing(10) #default space between widgets inside the layout

        cl.addWidget(self.logo_img, 0, Qt.AlignHCenter) #number 0 is the stretch (empty space) aligned in the center horizontally
        cl.addWidget(title)
        cl.addWidget(subtitle)
        cl.addSpacing(8) #adds to the default spacing for everything under this point. only affects this location

        wrapper = QWidget()
        wrapper_layout = QHBoxLayout(wrapper)
        wrapper_layout.addStretch()
        wrapper_layout.addLayout(form)
        wrapper_layout.addStretch()

        cl.addWidget(wrapper)
        cl.addSpacing(6)
        cl.addLayout(actions)

        root = QVBoxLayout(self) #this makes root the main layout of the window (self is the registration Dialog)
        root.addStretch()
        root.addWidget(card, 0, Qt.AlignHCenter)
        root.addStretch()

        # ===== Signals =====
        for w in (self.name, self.username, self.email, self.password, self.confirm): #iterates over all of them
            w.textChanged.connect(self._validate) #everytime the inputted text changes, run its specific validate function
            w.setMinimumWidth(200)
            w.setMinimumHeight(40)

        self.terms.stateChanged.connect(self._validate) #when the terms checkbox is checked/unchecked, run its validate function
        self.toggle_pw.toggled.connect(lambda c: self._toggle(self.password, self.toggle_pw, c))
        self.toggle_cpw.toggled.connect(lambda c: self._toggle(self.confirm, self.toggle_cpw, c)) #check if button is checked or not
        self.submit_btn.clicked.connect(self._submit) #runs submit function when the submit button is clicked 
        self.cancel_btn.clicked.connect(self.reject) #reject closes the dialog and sets it as rejected 

        self._apply_styles() #calls the styling on them
        self._validate() #validates everything

    def _show_terms_popup(self, _link: str): #to open the TermsWidget dialog when the link is clicker
        dlg = TermsWidget(self) #the dialog
        dlg.exec_()  # modal popup

    # ===== UI Behavior =====
    def _toggle(self, field, button, checked): #to show password or hide it
        field.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password) #setEchoMode controls how the text is displayed
        #QLineEdit.Normal means it looks like normal text as inputted when "show" is checked
        #else, if show iisn't checked, show it in the password format (bullets instead of real characters)
        button.setText("Hide" if checked else "Show") #change the text shown on the button depending on whether it is checked or not

    def _validate(self): #check if the format of the inputs is allowed
        n = bool(NAME_RX.match(self.name.text().strip())) #if the name matches the format we supplied at the top of the page
        #.text() gets the current text inside it as a python string
        #.split() removes any space/tabs/newline at the beginning or end of the input
        u = bool(USERNAME_RX.match(self.username.text().strip()))
        e = bool(EMAIL_RE.match(self.email.text().strip()))
        p = len(self.password.text()) >= 8 #minimum length of the pasword
        c = self.password.text() == self.confirm.text()
        t = self.terms.isChecked() #cannot go on without having agreed to the terms and condition

        #make the error messages visible when validate is false
        self.err_name.setVisible(not n)
        self.err_user.setVisible(not u)
        self.err_email.setVisible(not e)
        self.err_pw.setVisible(not p)
        self.err_match.setVisible(not c)
        self.err_terms.setVisible(not t)

        self.submit_btn.setEnabled(n and u and e and p and c and t) 
        #we can click on the submit button if and only if everything matches the required format and everything is validated/ no error messages.


    def _submit(self): #function that runs when we click submit
        print("hello") #debug print to console so we know the function is being called
        name = self.name.text().strip() #get the text as a string and remove any leading/trailing whitespace
        username = self.username.text().strip()
        email = self.email.text().strip()
        password = self.password.text()

        success, response = backend_client.register_user(username, password, name, email) #connects it to backend side
        #calls on function register_user in backend_client
        #this function returns a boolean called success and a message called response

        if success: #if register_user worked
            QMessageBox.information(self, "Success", response) #returns the parent dialog, "success" and the message "user registered successfulyly"
            self.submitted.emit({ #Emits your custom submitted signal with a dict of user data. helps for login autofill
                "username": username,
                "password": password,
                "name": name,
                "email": email
            })
            self.accept() #closes the dialog as accepted
        elif "already exists" in response.lower(): #returns the response in all lowercase -> user already exists
            QMessageBox.warning(self, "Username Taken", "That username already exists. Try another one.") #return error message
        else: #any other reason why it didn't work
            QMessageBox.warning(self, "Error", response or "Unknown server response.") #return different error message

    

    # ===== Styles =====
    def _apply_styles(self): #styling of the widgets based on their type (QWidget, QLabel)
        #if there r multiple elements of the same type that we want to style differently, we use their setObjectName QType#ObjectName
        #example QLabel#logo for the title label only (which has a stored obkectName of "logo")
        #background is bacground color (between the element and its border. aka the padding). color is the color of the element itself
        #font-family means to try every font and use the first one that the user's device has and supports
        self.setStyleSheet("""
        QWidget { 
                background:#6B0F2A; 
                color:#E6E6E6; 
                font-size:14px; }
        QFrame#card { 
                    background: transparent; 
                    border:none; }
        QLabel#logo { 
                    font-size:24px; 
                    font-weight:700; 
                    color:#FFFFFF; }
        QLabel#subtitle { color:#E6D5E0; }
        QLineEdit { 
                    background:transparent; 
                    border:1px solid #9D3D56; 
                    border-radius:10px; padding:6px; }
        QLineEdit:focus { border:1px solid #E8D7C3; }
        QPushButton#primary { 
                            background:#D4AF77; 
                            color:#2D0A1F; 
                            border-radius:10px;
                            padding:10px;
                            font-weight:600; }
        QPushButton#primary:hover { background:#E0C08A; }
        QPushButton#toggle { 
                           background:#8D2847; 
                           border:1px solid #9D3D56; 
                           border-radius:8px; 
                           color:#FFFFFF; }
        QPushButton#toggle:hover { border-color:#E8D7C3; }
        QCheckBox { spacing:6px; }
        """)
        

# Demo:
if __name__ == "__main__":
    app = QApplication(sys.argv)
    dlg = RegistrationDialog()
    dlg.exec_()
