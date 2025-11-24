import sys
from PyQt5.QtCore import Qt, QRegularExpression
from PyQt5.QtGui import QRegularExpressionValidator, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QPushButton, QCheckBox, QLabel, QMessageBox, QSpacerItem,
    QSizePolicy, QFrame, QDialog
)

from registration_page import RegistrationDialog
from users_page import User
import backend_client


class LoginPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Login | AUBus") #title at the very very top
        self.setMinimumSize(500, 520) #page default size before user resizes it and he can't resize it smaller than this
        self.setAttribute(Qt.WA_StyledBackground, True) #lets css format style our pages
        self._build_ui() #adding the widgets/layouts to the page 
        self._apply_styles() #function mean to style the widgets (color, font, borders)

        # hold refs to windows to prevent garbage collection
        self._user_window = None

    # link registration page to login to use if user has no account
    def open_registration(self):
        dlg = RegistrationDialog(self) #opens the Main Window of registration page
        self.hide() #remove login page when registration page is open

        # when registration submits, prefill username then bring user back here
        def _prefill(payload):
            self.username.setText(payload.get("username", "")) #set the text of the username variable to the data held in username key
            #finds the value stored for the key username. payload is a dictionary
            self.password.setFocus() #put focus (input cursor) on the password box immediately

        dlg.submitted.connect(_prefill) #when we submit on registration page, run function "_prefill"
        dlg.finished.connect(lambda _: self.show()) #when we're done with the registration window, reopen login_page
        dlg.exec_()

    def _build_ui(self):
        outer = QVBoxLayout(self) #create layout with vertically positioned widgets
        outer.setContentsMargins(28, 28, 28, 28) #margin of contents in the layout. space between the border of an element and the border of another element.
        #Margin here is the space between the layout and the borders of the whole window/ parent widget
        outer.setSpacing(0) #this is for the space between the widgets INSIDE of the layout

        # Centered column like a web page
        center = QVBoxLayout()
        center.setSpacing(0)
        center.addSpacerItem(QSpacerItem(0, 40, QSizePolicy.Minimum, QSizePolicy.Expanding)) #adds empty gap to the layout
        #empty gap: base size: width=0, height=40, take only minimum width it needs, take as much vertical space as needed when the window grows

        card = QFrame() #creating a frame we're naming card
        card.setObjectName("card") #we will use the name card to style it in apply_style
        card.setMinimumWidth(360) #setting minimum width of the frame to 360px
        card_layout = QVBoxLayout(card) #create a vertical layout that belongs to the card widget, and call that layout so we can add stuff into it.
        #card is the parent widget
        card_layout.setContentsMargins(28, 28, 28, 28)
        card_layout.setSpacing(18)

        # Logo image
        self.logo_img = QLabel()
        self.logo_img.setObjectName("logoImg") #we will be referring to it a that
        pix = QPixmap("aub_logo.png")
        if not pix.isNull(): #pix.isNull means the image didn't load
            pix = pix.scaled(150, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation) #size of the logo
            #KeepAspectRation to keep the logo dimensions as window grows/contracts
            #SmoothTransformation makes it look smooth
            self.logo_img.setPixmap(pix) #puts the image inside the logo_img label
        self.logo_img.setAlignment(Qt.AlignCenter) #put it in the center of the label
        card_layout.addWidget(self.logo_img, 0, Qt.AlignHCenter)  #0 is stretch. horizontally center it inside the layout

        # title
        logo = QLabel("AUBus")
        logo.setObjectName("logo")
        logo.setAlignment(Qt.AlignCenter) #center it

        subtitle = QLabel("Log in to your account") #since vertical layout, then this shows under the title
        #every element shows under the other.
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)

        card_layout.addWidget(logo)
        card_layout.addWidget(subtitle) #add them to layout

        # Form
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft) #label aligned at the left
        form.setFormAlignment(Qt.AlignTop) #form is at the top
        form.setHorizontalSpacing(12) #space between objects positioned next to e/o
        form.setVerticalSpacing(12) #space between objects positioned over to e/o

        self.username = QLineEdit() #Editable box where user enters the username
        self.username.setPlaceholderText("enter username") #this is what is shown at default and what user writes over
        self.username.setClearButtonEnabled(True) #it is prefilled
        self.username.setObjectName("username")
        username_rx = QRegularExpression(r"^[A-Za-z0-9_]{3,20}$") 
        #username can only be between 3 and 20 characters which can be upper case or lower case letters, numbers from 0 to 9, or underscores _
        self.username.setValidator(QRegularExpressionValidator(username_rx, self)) #set it as the only valid format for username

        self.password = QLineEdit() #same as username but for password
        self.password.setPlaceholderText("password123")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setClearButtonEnabled(True)
        self.password.setObjectName("password")

        for w in (self.username, self.password): #creating width and height of username and password boxes.
            w.setMinimumWidth(200) #width is 200 px
            w.setMinimumHeight(40) #height is 40 px

        # Show/hide password toggle
        self.toggle_btn = QPushButton("Show") #creating the show password button
        self.toggle_btn.setObjectName("toggle")
        self.toggle_btn.setCheckable(True) #it can be checked (changed/toggled)
        self.toggle_btn.setCursor(Qt.PointingHandCursor) #when the cursor is on it, it turns into the hand that is pointing at the button (changes form)
        self.toggle_btn.setFixedHeight(30) #setting the show button's height
        self.toggle_btn.setFixedWidth(56)   #setting the show button's width

        pwd_row = QHBoxLayout()  #creating horizontal layout because we want the password box and show button to be on the same row
        pwd_row.setSpacing(8) #setting the spacing between the password box and the show/hide button
        pwd_row.addWidget(self.password, 1)  #adding the password box to the password row layout
        pwd_row.addWidget(self.toggle_btn, 0) #adding the show/hide box to the password row layout

        form.addRow("Username", self.username) #adding the username widget to the overall form (page)
        form.addRow("Password", pwd_row) #adding the password row layout to the overall form (page)

        card_layout.addLayout(form) #assigning card_layout as the layout of form

        # Remember

        self.remember = QCheckBox("Remember me") #remember me is a box that is checked and unchecked
        card_layout.addWidget(self.remember)

        # Submit
        self.submit = QPushButton("Sign in") #creating submit button
        self.submit.setCursor(Qt.PointingHandCursor) # cursor changes form to hand when cursor is over it
        self.submit.setDefault(True)                 # pressing Enter is like pressing submit
        self.submit.setObjectName("primary")    #referring to the object as primary
        self.submit.setFixedHeight(42)   #size of the button
        card_layout.addWidget(self.submit)  #adding it to the form layout

        # Divider + create account
        divider = QFrame() #line between the submit button and the "don't have an accout" line
        divider.setFrameShape(QFrame.HLine) #making it a line
        divider.setObjectName("divider")
        card_layout.addWidget(divider) #adding it to the form/page

        create_row = QHBoxLayout() #creating a new row under the divider for the "don't have an account" label and "create one button"
        create_row.setSpacing(6) #spacing between the divider and the row
        lbl = QLabel("Don't have an account?") #what it shows
        create = QPushButton("Create an account!") #had to do it seperately because it's actually a button that looks like a link
        create.setFlat(True) #no border, no background. doesn't look like a button.
        create.setCursor(Qt.PointingHandCursor) #cursor changes form when over the link 
        create.setObjectName("linkLike")
        create_row.addStretch(1) #adds expanding empty space in the layout (all widgets are to one side and takes extra room when window grows)
        create_row.addWidget(lbl) #adding "don't have an account?" to the layout
        create_row.addWidget(create) #adding "create an account" to the layout
        create_row.addStretch(1)
        card_layout.addLayout(create_row) #adding the create row to the form layout

        center.addWidget(card, 0, Qt.AlignHCenter)
        center.addSpacerItem(QSpacerItem(0, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        outer.addLayout(center)

        # Events
        self.toggle_btn.toggled.connect(self._toggle_password) #when button is clicked, run function "toggle password"
        self.submit.clicked.connect(self._on_submit) #same but for submit/ "sign in"
        create.clicked.connect(self.open_registration) #same but for "create an account"

    def _toggle_password(self, checked: bool): #defining the function tht will be executed when the toggle_btn is clicked
        self.password.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password) #if checked, show password row as a normal text, else show it as a password format (encrypted)
        self.toggle_btn.setText("Hide" if checked else "Show") #if checked let the button show "Hide", else show "show"

    def _on_submit(self):
        username = self.username.text().strip() #.text() returns the string currently in the box, .strip() removes any extra soaces (left at the end or wtv)
        pwd = self.password.text() #.text90 returns text in the box

        # Client-side validation
        if not username: #if nothing was written in username
            self._warn("Missing username", "Please enter your username.") #print warning empty field
            self.username.setFocus()
            return
        if self.username.validator(): #if username format is incorrect (doesnt follow the _rx)
            st = self.username.validator().validate(username, 0)[0] #Check the username string using the line edit’s validator, and store whether it’s valid/invalid in st
            if st != QRegularExpressionValidator.Acceptable: #if username is not a valid format
                self._warn("Invalid username", "Please enter a valid username.") #print warning invalid
                self.username.setFocus() #put focus (input cursor) on the username box
                return
        if not pwd: #if password box is empty
            self._warn("Missing password", "Please enter your password.") #print warning empty field
            self.password.setFocus() #put focus (input cursor) on the password box
            return

        self.submit.setEnabled(False) #we can't click the submit button yet until everything is valid
        self.submit.setText("Signing in…") #text on the submit button
        QApplication.processEvents() #processes any button click put in the "Events" section

        ok = backend_client.authenticate(username, pwd) #backend_client handles tallking to the server/backend
        #it sends a login request to the backend and return True or False.

        self.submit.setEnabled(True) #can now click on the submit button
        self.submit.setText("Sign in")

        if ok: #authenticate returns true -> user window opens
            self.hide() #close login_page
            user = User(username, pwd) #save the user page with that username and password into the variable user
            user.show() #open user page
            user.raise_() #put the user page on the front, on top of any other overlapping windows
            user.activateWindow() #makes it the active window between all the overlapping windows
            self._user_window = user   # keep a ref so it doesn't get GC'd
        else: #authenticate returns false -> throws error
            self._warn("Login failed", "Incorrect username or password.") #warning if the password and username don't match


    def _warn(self, title, msg): #error message format
        QMessageBox.warning(self, title, msg) #opens a small warning box containing the error message

    def _apply_styles(self): #styling of the widgets based on their type (QWidget, QLabel)
        #if there r multiple elements of the same type that we want to style differently, we use their setObjectName QType#ObjectName
        #example QLabel#logo for the title label only (which has a stored obkectName of "logo")
        #background is bacground color (between the element and its border. aka the padding). color is the color of the element itself
        #font-family means to try every font and use the first one that the user's device has and supports
        self.setStyleSheet("""
        QWidget {
            background: #6B0F2A;
            color: #E6E6E6; 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", "Liberation Sans", sans-serif;
            font-size: 14px;
        }
        QFrame#card { background: transparent; border: none; }
        QLabel#logo { font-size: 24px; font-weight: 700; letter-spacing: 0.3px; margin-bottom: 2px; color: #FFFFFF; }
        QLabel#subtitle { color: #E6D5E0; }
        QLineEdit {
            background: transparent;
            border: 1px solid #9D3D56;
            border-radius: 10px;
            padding: 10px 12px;
            selection-background-color: #D4AF77;
            selection-color: #2D0A1F;
        }
        QLineEdit:focus { border: 1px solid #E8D7C3; background: transparent; }
        QPushButton#primary {
            background: #D4AF77; border: none; border-radius: 10px; padding: 10px 14px; font-weight: 600; color: #2D0A1F;
        }
        QPushButton#primary:hover { background: #E0C08A; }
        QPushButton#primary:pressed { background: #C8A882; }
        QPushButton#primary:disabled { background: #2A2A2A; color: #7A7A7A; }
        QPushButton#toggle {
            background: #8D2847; border: 1px solid #9D3D56; border-radius: 8px; padding: 6px 8px; font-weight: 600; color: #FFFFFF;
        }
        QPushButton#toggle:hover { border-color: #E8D7C3; }
        QPushButton#linkLike { color: #E8D7C3; text-decoration: underline; border: none; padding: 4px 6px; }
        QPushButton#linkLike:hover { color: #F4E4D7; }
        QCheckBox { spacing: 6px; }
        QFrame#divider { background: #9D3D56; min-height: 1px; }
        """)


def main(): #testing block
    app = QApplication(sys.argv)
    w = LoginPage()
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
