# browse_drivers_dialog.py
# Dialog for browsing all drivers with filtering by area

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QScrollArea, QWidget, QFrame, QMessageBox
)
from PyQt5.QtGui import QFont
import backend_client


class BrowseDriversDialog(QDialog):
    """
    Dialog for browsing all available drivers.
    Allows filtering by area and displays driver info including ratings and schedules.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_driver = None
        self.all_drivers = []
        self.filtered_drivers = []

        self.setWindowTitle("Browse Drivers | AUBus")
        self.setMinimumSize(700, 600)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._build_ui()
        self._apply_styles()
        self._load_drivers()

    def _build_ui(self):
        """Build the dialog UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # Title
        title = QLabel("Browse Available Drivers")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setStyleSheet("color: #670f0f; margin-bottom: 10px;")
        layout.addWidget(title)

        # Filter section
        filter_frame = QFrame()
        filter_frame.setObjectName("filterFrame")
        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.setContentsMargins(10, 10, 10, 10)

        filter_label = QLabel("Filter by Area:")
        filter_label.setFont(QFont("Arial", 10, QFont.Bold))
        filter_layout.addWidget(filter_label)

        self.area_filter = QComboBox()
        self.area_filter.addItem("All Areas")
        self.area_filter.currentTextChanged.connect(self._apply_filter) 
        #if the text inside the drop down list changed (different area selected) triggers signal that runs the function _apply_filter
        filter_layout.addWidget(self.area_filter, 1)

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self._load_drivers) #if button is clicked, run _load_drivers
        filter_layout.addWidget(refresh_btn)

        layout.addWidget(filter_frame)

        # Scroll area for driver cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        self.drivers_container = QWidget()
        self.drivers_layout = QVBoxLayout(self.drivers_container)
        self.drivers_layout.setSpacing(10)
        self.drivers_layout.setContentsMargins(5, 5, 5, 5)

        scroll.setWidget(self.drivers_container)
        layout.addWidget(scroll, 1)

        # Bottom buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(40)
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)

    def _apply_styles(self):
        """Apply custom styles to the dialog."""
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f5;
            }
            QLabel {
                color: #333;
            }
            #filterFrame {
                background-color: white;
                border: 2px solid #670f0f;
                border-radius: 8px;
            }
            QComboBox {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: white;
                font-size: 10pt;
            }
            QPushButton {
                background-color: #670f0f;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-size: 10pt;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #8b1515;
            }
            QPushButton:pressed {
                background-color: #550c0c;
            }
        """)

    def _load_drivers(self):
        """Load all drivers from backend."""
        self.all_drivers = backend_client.get_all_drivers() #run the function from backend_client

        if not self.all_drivers: #empty list
            QMessageBox.information(self, "No Drivers", "No drivers are currently registered in the system.")
            return

        # Extract unique areas for filter
        areas = set() #create an empty set
        for driver in self.all_drivers:
            area = driver.get("area", "Unknown") #Try to read the "area" field from the driver. if "area" doesn’t exist, use "Unknown" instead.
            if area: #exists
                areas.add(area)

        # Update filter dropdown
        current_filter = self.area_filter.currentText()
        self.area_filter.clear()
        self.area_filter.addItem("All Areas")
        for area in sorted(areas): #alphabetically
            self.area_filter.addItem(area)

        #try to preserve the user's last filter selection.
        #if that area no longer exists, fall back to "All Areas".
        index = self.area_filter.findText(current_filter)
        if index >= 0:
            self.area_filter.setCurrentIndex(index)
        else:
            self._apply_filter("All Areas")

    def _apply_filter(self, area_text):
        #Filter drivers by selected area

        #clear existing driver cards
        for i in reversed(range(self.drivers_layout.count())): #loops from last to first
            widget = self.drivers_layout.itemAt(i).widget() #get the layout item at position i, then get the actual widget inside it.
            if widget:
                widget.deleteLater() #if there is a widget, schedule it for deletion

        # Filter drivers
        if area_text == "All Areas":
            self.filtered_drivers = self.all_drivers
        else:
            self.filtered_drivers = [d for d in self.all_drivers if d.get("area") == area_text] #compare areas and return list

        # Display filtered drivers
        if not self.filtered_drivers:
            no_results = QLabel("No drivers found in this area.")
            no_results.setAlignment(Qt.AlignCenter)
            no_results.setStyleSheet("color: #666; font-style: italic; padding: 20px;")
            self.drivers_layout.addWidget(no_results)
        else:
            for driver in self.filtered_drivers:
                card = self._create_driver_card(driver) #to box that shows driver info + rating + "choose"
                self.drivers_layout.addWidget(card)

        self.drivers_layout.addStretch()

    def _create_driver_card(self, driver):
        """Create a card widget for a driver."""
        card = QFrame()
        card.setObjectName("driverCard")
        card.setStyleSheet("""
            #driverCard {
                background-color: white;
                border: 2px solid #ddd;
                border-radius: 10px;
                padding: 15px;
            }
            #driverCard:hover {
                border-color: #670f0f;
            }
        """)

        layout = QVBoxLayout(card)
        layout.setSpacing(8)

        # Driver name and rating
        header_layout = QHBoxLayout()

        name = driver.get("real_name", driver.get("username", "Unknown"))
        name_label = QLabel(f"<b>{name}</b>")
        name_label.setFont(QFont("Arial", 12, QFont.Bold))
        name_label.setStyleSheet("color: #670f0f;")
        header_layout.addWidget(name_label)

        header_layout.addStretch()

        # Rating
        avg_rating = driver.get("avg_rating")
        num_ratings = driver.get("num_ratings", 0)
        if avg_rating is not None:
            rating_label = QLabel(f"⭐ {avg_rating}/5 ({num_ratings} ratings)")
            rating_label.setStyleSheet("color: #D4AF77; font-weight: bold;")
        else:
            rating_label = QLabel("⭐ No ratings yet")
            rating_label.setStyleSheet("color: #999;")
        header_layout.addWidget(rating_label)

        layout.addLayout(header_layout)

        # Area
        area = driver.get("area", "Unknown")
        area_label = QLabel(f"📍 Area: <b>{area}</b>")
        layout.addWidget(area_label)

        # Schedule
        schedule_text = self._format_schedule(driver)
        schedule_label = QLabel(f"📅 Schedule: {schedule_text}")
        schedule_label.setWordWrap(True) #let the text go to the next line instead of overflowing in one long line.”
        layout.addWidget(schedule_label)

        # Car info
        car_model = driver.get("car_model", "N/A")
        car_type = driver.get("car_type", "N/A")
        if car_model and car_model.strip(): #remove extra whitespace
            car_label = QLabel(f"🚗 Car: {car_model} ({car_type})")
            layout.addWidget(car_label)

        # Select button
        select_btn = QPushButton("Select This Driver")
        select_btn.setFixedHeight(35)
        select_btn.clicked.connect(lambda: self._select_driver(driver)) #signal runs this
        layout.addWidget(select_btn)

        return card

    def _format_schedule(self, driver):
        """Format driver's weekly schedule for display."""
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        schedule_parts = []

        for day in days:
            key = f"{day.lower()[:3]}_depart"  # mon_depart, tue_depart, etc.
            #day.lower returns it in lowercase [:3] gives the first 3 letters mon, tue
            minutes = driver.get(key) #get corresponding departure time for each day

            if minutes is not None: #isn't a day off
                hours = minutes // 60
                mins = minutes % 60
                time_str = f"{hours:02d}:{mins:02d}" #02 for the number of elements so if it's 9 and 5 -> 09:05
                schedule_parts.append(f"{day[:3]}: {time_str}") #add the schedule
            else:
                schedule_parts.append(f"{day[:3]}: Off") #add day off

        return ", ".join(schedule_parts) #make it a single statement in which each day: time is seperated to the other by a ,

    def _select_driver(self, driver):
        """Handle driver selection."""
        self.selected_driver = driver.get("username")
        self.accept()

    def get_selected_driver(self):
        """Return the selected driver's username or None."""
        return self.selected_driver
    
#_select_driver -> handles the clicked signal and stores the choice
#get_selected_driver -> lets the outside world read that choice