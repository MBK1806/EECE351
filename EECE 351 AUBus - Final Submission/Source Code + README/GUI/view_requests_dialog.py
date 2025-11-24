# view_requests_dialog.py
import sys
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QScrollArea, QWidget, QFrame, QMessageBox
)
from PyQt5.QtGui import QFont
import backend_client


class RequestCard(QFrame): # a single card that represents one pending ride request, build card and wires the "accept ride"button
    """Individual ride request card."""

    def __init__(self, request_data, on_accept_callback, parent=None): #on_accept_callback= function to call when accept button is clicked
        super().__init__(parent)
        # stores request_data and callback in the object
        self.request_data = request_data
        self.on_accept_callback = on_accept_callback # connects it to dialog

        self.setObjectName("requestCard")
        self.setFrameShape(QFrame.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        # Header: Username, rating, and time
        header = QHBoxLayout()
        username_lbl = QLabel(f"👤 {request_data['username']}")
        username_lbl.setFont(QFont("Arial", 14, QFont.Bold))
        username_lbl.setStyleSheet("color: #670f0f;")

        # Display passenger rating
        passenger_rating = request_data.get('passenger_rating')
        rating_count = request_data.get('passenger_rating_count', 0)
        if passenger_rating is not None:
            rating_lbl = QLabel(f"⭐ {passenger_rating}/5 ({rating_count})")
            rating_lbl.setStyleSheet("color: #D4AF77; font-weight: bold; font-size: 11px;")
        else:
            rating_lbl = QLabel("⭐ No ratings yet")
            rating_lbl.setStyleSheet("color: #999; font-size: 11px;")

        time_lbl = QLabel(f"⏰ {request_data['time']}")
        time_lbl.setFont(QFont("Arial", 12))

        header.addWidget(username_lbl)
        header.addSpacing(10)
        header.addWidget(rating_lbl)
        header.addStretch()
        header.addWidget(time_lbl)
        layout.addLayout(header)

        # Direction and day info
        direction = request_data.get('direction', 'to_aub')
        day = request_data.get('day_of_week', 'N/A')
        direction_text = "To AUB" if direction == "to_aub" else "From AUB"
        info_lbl = QLabel(f"🔄 {direction_text}  |  📅 {day}")
        info_lbl.setStyleSheet("color: #670f0f; font-size: 11px; font-weight: bold; margin-bottom: 5px;")
        layout.addWidget(info_lbl)

        # Details
        city_lbl = QLabel(f"🏙️ City: {request_data['city']}")
        pickup_lbl = QLabel(f"📍 Pickup: {request_data['pickup']}")
        dest_lbl = QLabel(f"🎯 Destination: {request_data['dest']}")

        for lbl in [city_lbl, pickup_lbl, dest_lbl]:
            lbl.setStyleSheet("color: #333; font-size: 12px;")
            layout.addWidget(lbl)

        # Karaoke indicator
        if request_data.get('karaoke') == 1:
            karaoke_lbl = QLabel("🎤 Karaoke Carpool")
            karaoke_lbl.setStyleSheet("color: #670f0f; font-weight: bold;")
            layout.addWidget(karaoke_lbl)

        # Creates Accept button and connects it to _on_accept
        accept_btn = QPushButton("Accept Ride")
        accept_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border-radius: 8px;
                padding: 10px;
                font-size: 12pt;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #218838;
            }
        """)
        accept_btn.clicked.connect(self._on_accept)
        layout.addWidget(accept_btn)

    def _on_accept(self): #runs when user clicks accept ride button; checks if callback exists and calls it with this card's request id
        if self.on_accept_callback:
            self.on_accept_callback(self.request_data['request_id'])


class ViewRequestsDialog(QDialog):
    """Dialog to view and accept pending ride requests."""

    def __init__(self, driver_username, parent=None):
        super().__init__(parent)
        self.driver_username = driver_username # saves driver username so backend knows which requests to list
        self.accepted_request_id = None # store what driver accepts
        self.accepted_passenger = None
        self.setWindowTitle("Pending Ride Requests")
        self.setMinimumSize(700, 600)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._build_ui() # builds all widgets/layouts
        self._apply_styles()
        self._load_requests() #fetch & display pending requests

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # Title
        title = QLabel("Pending Ride Requests")
        title.setFont(QFont("Arial", 18, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #670f0f; margin-bottom: 12px;")
        layout.addWidget(title)

        # Scrollable area for request cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("scrollArea")

        self.container = QWidget()
        self.container_layout = QVBoxLayout(self.container)
        self.container_layout.setSpacing(12)
        self.container_layout.setContentsMargins(8, 8, 8, 8)
        scroll.setWidget(self.container)

        layout.addWidget(scroll)

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("secondaryButton")
        refresh_btn.clicked.connect(self._load_requests)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("secondaryButton")
        close_btn.clicked.connect(self.reject)

        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def _load_requests(self): #called by refresh button, automatically in _init_ to load at opening and after a failed accept to update list
        """Fetch pending requests from backend and display them."""
        # Clear old cards
        while self.container_layout.count(): 
            child = self.container_layout.takeAt(0)#remove each item from layout, if item is a widget then schedules it for deletion
            if child.widget():
                child.widget().deleteLater()

        # Fetch requests (JSON) from backend
        requests = backend_client.list_requests(self.driver_username)

        if not requests:
            no_requests = QLabel("No pending ride requests at this time.")
            no_requests.setAlignment(Qt.AlignCenter)
            no_requests.setStyleSheet("color: #999; font-size: 14px; padding: 40px;")
            self.container_layout.addWidget(no_requests)
            return

        # Display requests (map JSON fields to expected format)
        for req in requests: # for each request, map backend field names into requestCard formatL from passenger--> username and destination--> dest
            # Convert time_minutes to HH:MM format
            time_str = f"{req.get('time_minutes', 0) // 60:02d}:{req.get('time_minutes', 0) % 60:02d}"

            request_data = { 
                'request_id': req.get('request_id'),
                'username': req.get('passenger'),  # Map 'passenger' to 'username'
                'time': time_str,
                'city': req.get('city', ''),
                'pickup': req.get('pickup', ''),
                'dest': req.get('destination', ''),
                'karaoke': 1 if req.get('karaoke') else 0,
                'passenger_rating': req.get('passenger_rating'),
                'passenger_rating_count': req.get('passenger_rating_count', 0),
                'direction': req.get('direction', 'to_aub'),
                'day_of_week': req.get('day_of_week', 'N/A')
            }
            card = RequestCard(request_data, self._on_accept_request, self) #create the request card
            self.container_layout.addWidget(card) #connects it to UI

        self.container_layout.addStretch()

    def _parse_request_line(self, line):
        """Parse a request line from backend response."""
        try:
            parts = {}
            tokens = line.split()

            for token in tokens:
                if '=' in token:
                    key, val = token.split('=', 1)
                    parts[key] = val

            return {
                'request_id': int(parts.get('ID', 0)),
                'username': parts.get('user', ''),
                'time': parts.get('time', ''),
                'city': parts.get('city', '').replace('_', ' '),
                'pickup': parts.get('pickup', '').replace('_', ' '),
                'dest': parts.get('dest', '').replace('_', ' '),
                'karaoke': int(parts.get('karaoke', 0)),
            }
        except Exception as e:
            print(f"Error parsing request line: {e}")
            return None

    def _on_accept_request(self, request_id): #handles processes after driver clicks accept ride on a card
        """Handle accepting a ride request."""
        success, message, passenger, contact = backend_client.accept_ride(self.driver_username, request_id)
# calls backend and backend decided if accept is valid ( if request hasnt already been taken by other driver)
        if success:
            # Store the accepted request info
            self.accepted_request_id = request_id
            self.accepted_passenger = passenger

            QMessageBox.information(# show info pop up
                self,
                "Ride Accepted",
                f"You've accepted request #{request_id}!\nPassenger: {passenger or 'Unknown'}"
            )
            self.accept()  # Close dialog with Accepted status
        else:
            QMessageBox.warning(self, "Error", message)
            self._load_requests()  # Refresh list

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f5;
            }
            QFrame#requestCard {
                background-color: white;
                border: 2px solid #670f0f;
                border-radius: 12px;
                padding: 16px;
            }
            QScrollArea#scrollArea {
                background-color: transparent;
                border: none;
            }
            QPushButton#secondaryButton {
                background-color: #670f0f;
                color: white;
                border-radius: 8px;
                padding: 10px 24px;
                font-size: 11pt;
                font-weight: bold;
            }
            QPushButton#secondaryButton:hover {
                background-color: #8a1414;
            }
        """)


# Test
if __name__ == "__main__":
    app = QApplication(sys.argv)
    dlg = ViewRequestsDialog("test_driver")
    dlg.exec_()
