# rating_dialog.py
import sys
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QTextEdit, QMessageBox
)
from PyQt5.QtGui import QFont
import backend_client # rating dialog only collects rating from the user and lets backend client handle the server communication
#dialog window--> popup window that shows on top of main app to handle one specific task then it closes

class RatingDialog(QDialog): # inherits from QDialog so it behaves like a dialog window
    """Dialog for rating a completed ride."""

    rating_submitted = pyqtSignal() #defining new signal, after rating is successfully done,dialog can emit signal so main gui can update history and rating display

    def __init__(self, username, request_id, other_user, role="passenger", parent=None):
        super().__init__(parent)
        self.username = username # who is doing the rating
        self.request_id = request_id #ride being rated
        self.other_user = other_user #who we are rating
        self.role = role  # "passenger" or "driver"
        self.selected_rating = 0 # no chosen rating yet

        self.setWindowTitle(f"Rate Your Ride - #{request_id}")
        self.setMinimumSize(450, 400)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._build_ui()
        self._apply_styles()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Title
        title = QLabel(f"⭐ Rate {'Driver' if self.role == 'passenger' else 'Passenger'}")
        title.setFont(QFont("Arial", 18, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #670f0f; margin-bottom: 8px;")
        layout.addWidget(title)

        # Subtitle
        subtitle = QLabel(f"How was your ride with {self.other_user}?")
        subtitle.setFont(QFont("Arial", 12))
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #666; margin-bottom: 12px;")
        layout.addWidget(subtitle)

        # Star rating buttons
        stars_row = QHBoxLayout()
        stars_row.addStretch()

        self.star_buttons = []
        for i in range(1, 6):
            btn = QPushButton("☆") # create a buttin 
            btn.setObjectName("starButton")
            btn.setFixedSize(60, 60)
            btn.setFont(QFont("Arial", 28))
            btn.setCursor(Qt.PointingHandCursor) # cursor becomes hand on hover
            btn.clicked.connect(lambda checked, rating=i: self._set_rating(rating)) 
            # when button is clicked, it calls set rating method , rating=i captures loop value so amount of star buttons clicked
            self.star_buttons.append(btn) # save button to list
            stars_row.addWidget(btn)

        stars_row.addStretch()
        layout.addLayout(stars_row)

        # Rating label
        self.rating_label = QLabel("Select a rating")
        self.rating_label.setAlignment(Qt.AlignCenter)
        self.rating_label.setFont(QFont("Arial", 12))
        self.rating_label.setStyleSheet("color: #999; margin-top: 8px;")
        layout.addWidget(self.rating_label)

        # Comment box
        comment_label = QLabel("💭 Add a comment (optional):")
        comment_label.setFont(QFont("Arial", 11, QFont.Bold))
        comment_label.setStyleSheet("color: #670f0f;")
        layout.addWidget(comment_label)

        self.comment_box = QTextEdit()
        self.comment_box.setPlaceholderText("Share your experience...")
        self.comment_box.setMaximumHeight(100)
        layout.addWidget(self.comment_box)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancelButton")
        cancel_btn.clicked.connect(self.reject) # closes dialog 

        self.submit_btn = QPushButton("Submit Rating")
        self.submit_btn.setObjectName("submitButton")
        self.submit_btn.setEnabled(False) # submit button is disabled until you click on stars
        self.submit_btn.clicked.connect(self._submit_rating) # when you click on submit--> runs _submit_rating()

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.submit_btn)
        layout.addLayout(btn_row)

    def _set_rating(self, rating): # handles clicking a star
        """Set the selected rating and update stars."""
        self.selected_rating = rating # store the previosuly chosen rating

        # Update star buttons
        for i, btn in enumerate(self.star_buttons, start=1):
            if i <= rating:
                btn.setText("★") # fill star with color if star index<=rating otherwise emoty star
                btn.setStyleSheet("QPushButton#starButton { color: #D4AF77; background: transparent; border: none; }")
            else:
                btn.setText("☆")
                btn.setStyleSheet("QPushButton#starButton { color: #ccc; background: transparent; border: none; }")

        # Update label
        labels = ["", "Poor", "Fair", "Good", "Very Good", "Excellent"]
        self.rating_label.setText(f"{rating}/5 - {labels[rating]}")
        self.rating_label.setStyleSheet("color: #D4AF77; font-weight: bold;")

        # Enable submit button
        self.submit_btn.setEnabled(True) # enable submit now that the rating exists

    def _submit_rating(self):
        """Submit the rating to the backend."""
        if self.selected_rating == 0:
            QMessageBox.warning(self, "No Rating", "Please select a rating.")
            return

        comment = self.comment_box.toPlainText().strip() #read comment text from text box

        # Send to backend (JSON)
        success, message = backend_client.rate_ride(  #calling backend_client--> builds json , opens short socket, sends info to backend
            
            self.username,
            self.request_id,
            self.selected_rating,
            comment
        ) # waits for response, closes socket and returns (success =bool, message="rating saved")

        if success:
            QMessageBox.information(self, "Success", message)
            self.rating_submitted.emit() #lets parent gui refresh ride history and rating stats
            self.accept() #closes dialog as submission fo rating was a success
        else:
            if "already rated" in message.lower():
                QMessageBox.information(self, "Already Rated", "You have already rated this ride.")
                self.reject() #close dialog as canceled
            else:
                QMessageBox.warning(self, "Error", f"Failed to submit rating:\n{message}")

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f5;
            }
            QLabel {
                color: #333;
            }
            QPushButton#starButton {
                background: transparent;
                border: none;
                color: #ccc;
            }
            QPushButton#starButton:hover {
                color: #D4AF77;
            }
            QTextEdit {
                background-color: white;
                border: 2px solid #670f0f;
                border-radius: 8px;
                padding: 8px;
                font-size: 11pt;
            }
            QPushButton#cancelButton {
                background-color: #999;
                color: white;
                border-radius: 8px;
                padding: 10px 24px;
                font-size: 11pt;
                font-weight: bold;
            }
            QPushButton#cancelButton:hover {
                background-color: #777;
            }
            QPushButton#submitButton {
                background-color: #670f0f;
                color: white;
                border-radius: 8px;
                padding: 10px 24px;
                font-size: 11pt;
                font-weight: bold;
            }
            QPushButton#submitButton:hover {
                background-color: #8a1414;
            }
            QPushButton#submitButton:disabled {
                background-color: #ccc;
                color: #666;
            }
        """)


# Test: only if we run this file alone
if __name__ == "__main__":
    app = QApplication(sys.argv) 
    dlg = RatingDialog("test_user", 123, "driver_name", "passenger")
    dlg.exec_()
