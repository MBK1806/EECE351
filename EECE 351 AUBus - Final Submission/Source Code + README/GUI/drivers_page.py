import sys, os, math
from PyQt5.QtCore import Qt, QTime, QTimer
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QLineEdit, QScrollArea, QFrame, QFileDialog, QMessageBox, QDialog
)
from PyQt5.QtGui import QFont, QPixmap
from view_requests_dialog import ViewRequestsDialog
from chat_window import P2PChatWindow
from notification_listener import NotificationListener
import backend_client

try:
    from PyQt5.QtWebEngineWidgets import QWebEngineView
    WEB_OK = True #if the import works -> WEB_OK is set to True, meaning: Web engine is available, we can use QWebEngineView.
except Exception:
    WEB_OK = False #if the import fails -> WEB_OK is False, meaning: “No web engine; don’t try to use browser-like widgets.”


def resolve_logo_path(filename="aub_logo_2.png"):
    candidates = [] #fro now empty array of possible locations for the logo
    script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    #sys.argv[0] -> the filename/path of the script you ran (e.g. drivers_page.py)
    #os.path.abspath() converts that to a full absolute path (e.g. Users/..../GUI/drivers_page.py)
    #os.path.dirname() removes the filename -> leaves only the folder path
    candidates += [ #this builds a list of possible locations for the logo:
        os.path.join(script_dir, filename), #stick folder names together to make a full path
        #ex: We have User/Desktop/.../GUI is script_dir and filename is logo -> User/Desktop/.../GUI/logo
        os.path.join(script_dir, "assets", filename), #look in a subfolder called assets -> User/Desktop/.../GUI/assets/logo
        os.path.join(os.getcwd(), filename), #Look for the image file in the folder from which you ran the command
        #getcwd = current working directory
        os.path.join(os.getcwd(), "assets", filename), #look in the subfolder inside your working directory
    ]
    for p in candidates: #goes through each candidate path
        if os.path.exists(p): #if file exists
            return p #return the path
    return None #else return none as in couldn't find the logo


class WeatherService:
    # Default coordinates for common cities
    CITIES = {
        "Beirut":  (33.8938, 35.5018), #city name: (latitude, longitude) coordinates
        "Saida":   (33.5606, 35.3981),
        "Tripoli": (34.4333, 35.8442),
    }

    def _geocode_city(self, city): #helper function to turn a city name into coordinates
        #get coordinates for any city using Nominatim API (free OpenStreetMap geocoding)
        try:
            import requests
            # use Nominatim for free geocoding
            r = requests.get( #response is stored in r. sends a GET request to the API of URL: 
                "https://nominatim.openstreetmap.org/search",  #this is the URL
                params={"q": city, "format": "json", "limit": 1}, #with these parameters
                # q is search for the city, we want a JSON response, return only the best one (limit = 1)
                headers={"User-Agent": "AUBus-App"}, #sets the AUBus app as the user_agent
                timeout=5, #raise an error if no response in 5 seconds
            )
            results = r.json() #converts the HTTP response body to Python objects from JSON
            if results: #not empty
                return (float(results[0]["lat"]), float(results[0]["lon"]))
            #takes the first result and reads latitude and longitude from it. converts them to float and returns them as a tuple
            return None #if there were no results return None
        except Exception: #if anything inside the try failed -> return None
            return None

    def get_current(self, city): #return a string describing current weather for that city
        try:
            import requests #tries to import
        except Exception: #if import fails (not installed) -> returns the string below and stops.
            return "Weather: install requests"

        # Try predefined cities first for speed (from dict CITIES above containing Beirut Tripoli and Saida already paired with their coordinates)
        coords = self.CITIES.get(city)

        # If not in predefined list, geocode it
        if not coords:
            coords = self._geocode_city(city) #run _geocode_city(on the new city)
            if not coords: #if coords is None or empty
                return f"{city}: not found" #return that we didn't find the location

        lat, lon = coords #unpacks the tuples in two variables lat and lon

        try:
            r = requests.get( #calls the Open-Meteo API and saves the HTTP response in r
                "https://api.open-meteo.com/v1/forecast",
                params={"latitude": lat, "longitude": lon, "current_weather": True}, #asks for current live weather
                timeout=6, #after 6 seconds waiting with no response, throw an error
            )
            cur = r.json().get("current_weather", {}) #converts response to JSON. takes current_weather part from it, if it doesn't exist use {} as default
            t = cur.get("temperature") 
            w = cur.get("windspeed")
            #if missing, both become None
            return f"{city}: {t}°C, wind {w} km/h" if t is not None else f"{city}: unavailable"
            #if temperature is not None return it and the windspeed. otherwise unavailable
        except Exception: #any failure will return unavailable
            return f"{city}: unavailable"


#tells browser this is an HTML file
#<meta charset="utf-8"> sets character encoding to utf-8
#html,body,#map{height:100%;margin:0;} makes them full height and removes default margins
#has floating box with eta and distance. eta-info styles it
#eta-info h3 styles headers inside the box. eta-info p styles normal text inside the box </style> means end of css block
#<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/> loads Leaflet’s CSS file from a CDN, so the map looks correct
#<script> starts a javascript block. var map=L.map('map').setView([33.8938,35.5018],12); creates a new LeafLet map inside the map division of the body part
#L.titleLayer... adds the background tiles from the URL with tile coords z,x,y. addTo(map) attaches this layer to the map. maximum zoom is 19
#routeLayer will hold the polyline showing the route.
#destMarker will hold the marker at the destination.
#setStudent function moves the driver marker to the new coords and recenters the map on the driver with zoom 12
"""showRoute to draw a route between a start point and end point
        if it's not null remove it to clear old route. same for the destination marker
        create a new marker and put it on the map, attach a popup destination (small infobox to the destination marker) and stores it in destMarker
        Builds the URL for routing API osrm.org and uses fetch function on the browser to call it
        convert HTTP response to JSON. then json checks if it's okay and that there's at least one route
        take the first route found. we get an array of coords (lon,lat) which map will change into (lat,lon) and then they will create a polyline on the map
        styles it and stores it in routeLayer so we can remove it later
        converts distance to kms and stores it (from meters). converts eta to minutes and stores it (from seconds)
        finally: makes the whole ETA box visible"""
#clearRoute removes any old routeLayer and destMarker
LEAFLET_HTML = """<!doctype html> 
<html><head>
<meta charset="utf-8">
<style>
html,body,#map{height:100%;margin:0;}
#eta-info{position:absolute;top:10px;right:10px;background:white;padding:10px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,0.3);z-index:1000;font-family:Arial;display:none;}
#eta-info h3{margin:0 0 8px 0;color:#670f0f;}
#eta-info p{margin:4px 0;color:#333;}
</style>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
</head><body>
<div id="eta-info">
  <h3>Route Info</h3>
  <p><strong>Distance:</strong> <span id="distance">-</span></p>
  <p><strong>ETA:</strong> <span id="eta">-</span></p>
</div>
<div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
var map=L.map('map').setView([33.8938,35.5018],12);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap contributors'}).addTo(map);
var driver=L.marker([33.8938,35.5018]).addTo(map).bindPopup('Driver');
var routeLayer=null;
var destMarker=null;

function setDriver(lat,lon){driver.setLatLng([lat,lon]);map.setView([lat,lon],12);}

function showRoute(startLat,startLon,endLat,endLon){
  if(routeLayer){map.removeLayer(routeLayer);}
  if(destMarker){map.removeLayer(destMarker);}
  destMarker=L.marker([endLat,endLon]).addTo(map).bindPopup('Destination');
  var url='https://router.project-osrm.org/route/v1/driving/'+startLon+','+startLat+';'+endLon+','+endLat+'?overview=full&geometries=geojson';
  fetch(url)
    .then(response=>response.json())
    .then(data=>{
      if(data.code==='Ok'&&data.routes.length>0){
        var route=data.routes[0];
        var coords=route.geometry.coordinates.map(c=>[c[1],c[0]]);
        routeLayer=L.polyline(coords,{color:'#670f0f',weight:4,opacity:0.7}).addTo(map);
        var bounds=L.latLngBounds([[startLat,startLon],[endLat,endLon]]);
        map.fitBounds(bounds,{padding:[50,50]});
        var distance=(route.distance/1000).toFixed(2)+' km';
        var duration=Math.round(route.duration/60)+' min';
        document.getElementById('distance').textContent=distance;
        document.getElementById('eta').textContent=duration;
        document.getElementById('eta-info').style.display='block';
      }
    })
    .catch(err=>console.error('Routing error:',err));
}

function clearRoute(){
  if(routeLayer){map.removeLayer(routeLayer);routeLayer=null;}
  if(destMarker){map.removeLayer(destMarker);destMarker=null;}
  document.getElementById('eta-info').style.display='none';
}
</script></body></html>
"""


class MapWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        self.page_loaded = False #starts as false because the webpage is not loaded yet
        self.pending_call = None #this will store a pending setDriver(lat, lon) call if we try to move the driver before the page finishes loading
        if WEB_OK: #checks like at the top of the page if QWebEngine was imported successfully
            self.view = QWebEngineView(self) #creates a new mini browser widget child of MapWidget which will display the HTML map
            self.view.loadFinished.connect(self._on_load_finished) #connects the loadFinished signal of the web view to your method _on_load_finished
            #when the HTML finishes loading, _on_load_finished(ok) will be called
            self.view.setHtml(LEAFLET_HTML) #loads the html file directly onto the web view
            v.addWidget(self.view)
        else: #if not imported
            lbl = QLabel("Install PyQtWebEngine to enable the map.") #error message
            lbl.setAlignment(Qt.AlignCenter) #centered
            v.addWidget(lbl)

    def _on_load_finished(self, ok):
        #Called when the web page finishes loading
        self.page_loaded = True
        if self.pending_call: #if there was a stored set_driver call from before the page loaded
            lat, lon = self.pending_call #unpack his coordinated
            self.view.page().runJavaScript(f"setDriver({lat},{lon});") #run the javascript function setDriver inside the web page
            self.pending_call = None #clear the pending call since we just used it

    def set_driver(self, lat, lon, zoom=12):
        #move the driver marker on the map
        if WEB_OK: #if web engine is available
            if self.page_loaded:
                self.view.page().runJavaScript(f"setDriver({lat},{lon});")
            else:
                # Store the call to execute after page loads
                self.pending_call = (lat, lon)

    def show_route(self, start_lat, start_lon, end_lat, end_lon):
        #Display route from start to end with ETA
        if WEB_OK and self.page_loaded:
            self.view.page().runJavaScript(
                f"showRoute({start_lat},{start_lon},{end_lat},{end_lon});" #runs the showRout from LEAFLET_HTML with these parameters
            )

    def clear_route(self):
        #Clear the displayed route
        if WEB_OK and self.page_loaded:
            self.view.page().runJavaScript("clearRoute();") #runs clearRoute from LEAFLET_HTML


class Driver(QMainWindow):
    """
    Driver page: visually the same as the user page (scrollable, big logo/title, weather, map, shortcuts),
    with driver-specific main actions and a Back to User Mode button.
    """
    def __init__(self, username="Driver", password=None):
        super().__init__()
        self.username = username
        self.password = password
        self.current_request_id = None
        self.current_passenger = None
        self.chat_window = None
        self.chat_port = 6000  # Default P2P port
        self.ride_was_canceled = False  # Flag to track if current ride was canceled
        self.weather = WeatherService()
        self.city_coords = self.weather.CITIES
        self.driver_pos = self.city_coords["Beirut"] #your initial driver position = Beirut’s coordinates.

        # Start notification listener if password provided (user logged in)
        self.listener = None
        if password: #if logged in
            self.listener = NotificationListener(username, password) #creates a NotificationListener object.
            # Use QueuedConnection to ensure slots run in main thread
            self.listener.new_request_received.connect(self._on_new_request_notification, Qt.QueuedConnection)
            #when the listener thread receives a "new ride request" event, it emits a signal called new_request_received
            #this signal connects to self._on_new_request_notification and runs it
            #Qt.QueuedConnection means: even though the listener runs in a separate thread, the slot the dignal connect to must run safely in the main GUI thread.
            self.listener.ride_canceled.connect(self._on_ride_canceled_notification, Qt.QueuedConnection) #if the passenger cancels a ride, UI gets notified -> reload UI state.
            self.listener.connection_lost.connect(self._on_connection_lost, Qt.QueuedConnection) #if server disconnects -> UI will show a warning or update connection status.
            self.listener.start() #launches the listener thread. begins communicating with the server in the background

        self.setWindowTitle("AUBus (Driver) - " + username)
        self.setGeometry(120, 120, 980, 780)
        self.setStyleSheet("background-color: #ffffff;")

        # Scrollable central area
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setStyleSheet("QScrollArea { border: none; }") #make the page scrollabe
        self.setCentralWidget(scroll) #make the scroll area the main content area of this window
        container = QWidget(); scroll.setWidget(container) #inside the scroll area, the actual content will go into container
        self.main_layout = QVBoxLayout(container); self.main_layout.setSpacing(18); self.main_layout.setContentsMargins(24, 24, 24, 24)
        #main_layout will be kinda like the whole page
        self.main_layout.addWidget(self._create_top_bar()) #at the very top (title + logo)
        self.map = MapWidget(self); self.map.setMinimumHeight(320); self.main_layout.addWidget(self.map) #add the map
        self.main_layout.addWidget(self._create_welcome_and_weather())
        self.schedule_widget = self._create_schedule_widget()
        self.main_layout.addWidget(self.schedule_widget)
        self.main_layout.addWidget(self._create_main_actions_driver())
        self.main_layout.addWidget(self._create_secondary_actions_driver())
        self.main_layout.addStretch()
        #^ different areas of the window

        self.map.set_driver(*self.driver_pos) #the star unpacks the tuple in driver_pos  to get latitude aand longitude. run set_driver on them
        self.refresh_weather() ##update the weather info

    def refresh_rating(self):
        """Refresh the driver's rating display."""
        print(f"[DEBUG] Refreshing rating for {self.username}")
        avg_rating, num_ratings = backend_client.get_user_rating(self.username)
        print(f"[DEBUG] Got rating: avg={avg_rating}, count={num_ratings}")

        if avg_rating is not None:
            rating_text = f"⭐ Your Rating: {avg_rating:.1f}/5 ({num_ratings} ratings)"
            rating_color = "#D4AF77"
        else:
            rating_text = "⭐ No ratings yet"
            rating_color = "#999"

        if hasattr(self, 'rating_label'):
            self.rating_label.setText(rating_text)
            self.rating_label.setStyleSheet(f"color:{rating_color}; margin-bottom:8px; font-weight:bold;")
            print(f"[DEBUG] Updated rating label to: {rating_text}")
        else:
            print("[DEBUG] rating_label not found!")

    # ---------- Top Bar ----------
    def _create_top_bar(self):
        top = QWidget(); v = QVBoxLayout(top); h = QHBoxLayout()
        h.addStretch(1)
        logo = QLabel()
        path = resolve_logo_path("aub_logo_2.png")
        if path: #if logo file is found
            pm = QPixmap(path).scaledToHeight(160, Qt.SmoothTransformation)
            #loads image file into QPixmap object. resizes height and makes it smooth
            logo.setPixmap(pm) #lable logo now shows the QPixmap object
        title = QLabel("AUBus")
        title.setFont(QFont("Arial", 44, QFont.Bold))
        title.setStyleSheet("color:#670f0f; padding-left: 16px;")

        h.addWidget(logo)
        h.addWidget(title)
        h.addStretch(1)
        v.addLayout(h)
        return top

    # ---------- Welcome + Weather (same widget, copy with driver text) ----------
    def _create_welcome_and_weather(self):
        f = QFrame()
        f.setStyleSheet("QFrame { border:2px solid #670f0f; border-radius:12px; padding:16px; }")
        v = QVBoxLayout(f)
        welcome = QLabel(f"Welcome, {self.username} (Driver)!") #to show the username of the driver user
        welcome.setFont(QFont("Arial", 20, QFont.Bold))
        welcome.setAlignment(Qt.AlignCenter)
        welcome.setStyleSheet("color:#670f0f;") #colors in hexcode (can use names for basic general blue-black etc)
        v.addWidget(welcome)

        # Get and display driver rating
        avg_rating, num_ratings = backend_client.get_user_rating(self.username)
        if avg_rating is not None:
            rating_text = f"⭐ Your Rating: {avg_rating:.1f}/5 ({num_ratings} ratings)"
            rating_color = "#D4AF77"
        else:
            rating_text = "⭐ No ratings yet"
            rating_color = "#999"

        self.rating_label = QLabel(rating_text)
        self.rating_label.setFont(QFont("Arial", 12))
        self.rating_label.setAlignment(Qt.AlignCenter)
        self.rating_label.setStyleSheet(f"color:{rating_color}; margin-bottom:8px; font-weight:bold;")
        v.addWidget(self.rating_label)

        row = QHBoxLayout()
        row.addWidget(QLabel("Working city:"))
        self.city_combo = QLineEdit(); self.city_combo.setText("Beirut")
        self.city_combo.setPlaceholderText("e.g., Beirut, Tripoli, Saida")
        row.addWidget(self.city_combo)
        
        self.weather_lbl = QLabel("—")
        row.addWidget(self.weather_lbl)

        btn = QPushButton("Refresh Weather")
        btn.clicked.connect(self.refresh_weather)
        row.addWidget(btn)
        row.addStretch(1); v.addLayout(row)
        return f

    def refresh_weather(self):
        city = self.city_combo.text().strip()
        if not city:
            city = "Beirut"  # Default if empty

        # Get weather
        self.weather_lbl.setText(self.weather.get_current(city))

        # Update map position - try predefined cities first, then geocode
        coords = self.city_coords.get(city)
        if not coords:
            # Geocode the city to get coordinates for map
            coords = self.weather._geocode_city(city)
            if not coords:
                coords = self.city_coords["Beirut"]  # Fallback to Beirut

        self.driver_pos = coords #tuple
        self.map.set_driver(*self.driver_pos) #the star unpacks the tuple in driver_pos  to get latitude aand longitude. run set_driver on them

    # ---------- Commuting Schedule Widget ----------
    def _create_schedule_widget(self):
        """Display driver's regular commuting schedule."""
        f = QFrame()
        f.setStyleSheet("QFrame { background:#f0f8ff; border:2px solid #670f0f; border-radius:12px; padding:16px; }")
        v = QVBoxLayout(f)

        title = QLabel("📅 Your Weekly Schedule")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color:#670f0f;")
        title.setAlignment(Qt.AlignCenter)
        v.addWidget(title)

        # Get driver profile from backend
        try:
            profile = backend_client.get_driver_profile(self.username) 
            #connects to backend and gets all the information stored about the driver based on his username
        except Exception as e: #if fails throw error message
            print(f"Error fetching driver profile: {e}")
            profile = {"has_profile": False} #doesn't have a profile saved

        if profile.get("has_profile"): #profile is a dict with has_profile as key with a boolean value. if True:
            area = profile.get("area", "N/A") #get the area. if it doesn't exist return N/A

            # Area info
            area_label = QLabel(f"📍 Pickup Area: {area}") #{area} because it's a changin variable
            area_label.setFont(QFont("Arial", 11))
            area_label.setStyleSheet("color:#666; margin-bottom:12px;")
            area_label.setAlignment(Qt.AlignCenter)
            v.addWidget(area_label)

            # Weekly schedule display (Monday-Friday, to AUB and from AUB)
            schedule = profile.get("schedule", {})
            schedule_return = profile.get("schedule_return", {})

            # TO AUB Section
            to_aub_label = QLabel("→ To AUB")
            to_aub_label.setFont(QFont("Arial", 12, QFont.Bold))
            to_aub_label.setStyleSheet("color:#670f0f; margin-top:8px;")
            to_aub_label.setAlignment(Qt.AlignCenter)
            v.addWidget(to_aub_label)

            # Create a horizontal layout for TO AUB days
            days_layout_to = QHBoxLayout()
            days_layout_to.setSpacing(8)

            days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            day_abbr = ["Mon", "Tue", "Wed", "Thu", "Fri"]

            for day, abbr in zip(days, day_abbr): #zip() pairs elements from two (or more) lists index-by-index
                day_frame = QFrame()
                day_frame.setStyleSheet("""
                    QFrame {
                        background: white;
                        border: 2px solid #670f0f;
                        border-radius: 8px;
                        padding: 8px;
                    }
                """)
                day_layout = QVBoxLayout(day_frame)
                day_layout.setSpacing(4)
                day_layout.setContentsMargins(6, 6, 6, 6)

                # Day label
                day_label = QLabel(abbr)
                day_label.setFont(QFont("Arial", 10, QFont.Bold))
                day_label.setStyleSheet("color:#670f0f; border:none;")
                day_label.setAlignment(Qt.AlignCenter)
                day_layout.addWidget(day_label)

                # Time or OFF status
                time_value = schedule.get(day, "off")
                if time_value and time_value != "off":
                    time_label = QLabel(time_value)
                    time_label.setFont(QFont("Arial", 11, QFont.Bold))
                    time_label.setStyleSheet("color:#28a745; border:none;")
                else:
                    time_label = QLabel("OFF")
                    time_label.setFont(QFont("Arial", 9))
                    time_label.setStyleSheet("color:#999; font-style:italic; border:none;")

                time_label.setAlignment(Qt.AlignCenter)
                day_layout.addWidget(time_label)

                days_layout_to.addWidget(day_frame)

            v.addLayout(days_layout_to)

            # FROM AUB Section
            from_aub_label = QLabel("← From AUB")
            from_aub_label.setFont(QFont("Arial", 12, QFont.Bold))
            from_aub_label.setStyleSheet("color:#670f0f; margin-top:12px;")
            from_aub_label.setAlignment(Qt.AlignCenter)
            v.addWidget(from_aub_label)

            # Create a horizontal layout for FROM AUB days
            days_layout_from = QHBoxLayout()
            days_layout_from.setSpacing(8)

            for day, abbr in zip(days, day_abbr): #zip() pairs elements from two (or more) lists index-by-index
                day_frame = QFrame()
                day_frame.setStyleSheet("""
                    QFrame {
                        background: white;
                        border: 2px solid #670f0f;
                        border-radius: 8px;
                        padding: 8px;
                    }
                """)
                day_layout = QVBoxLayout(day_frame)
                day_layout.setSpacing(4)
                day_layout.setContentsMargins(6, 6, 6, 6)

                # Day label
                day_label = QLabel(abbr)
                day_label.setFont(QFont("Arial", 10, QFont.Bold))
                day_label.setStyleSheet("color:#670f0f; border:none;")
                day_label.setAlignment(Qt.AlignCenter)
                day_layout.addWidget(day_label)

                # Time or OFF status
                time_value = schedule_return.get(day, "off")
                if time_value and time_value != "off":
                    time_label = QLabel(time_value)
                    time_label.setFont(QFont("Arial", 11, QFont.Bold))
                    time_label.setStyleSheet("color:#0069d9; border:none;")
                else:
                    time_label = QLabel("OFF")
                    time_label.setFont(QFont("Arial", 9))
                    time_label.setStyleSheet("color:#999; font-style:italic; border:none;")

                time_label.setAlignment(Qt.AlignCenter)
                day_layout.addWidget(time_label)

                days_layout_from.addWidget(day_frame)

            v.addLayout(days_layout_from)

            # Add note
            note_label = QLabel("⏰ Departure times • Matching rides within ±15 min")
            note_label.setStyleSheet("color:#888; font-size:9pt; margin-top:12px;")
            note_label.setAlignment(Qt.AlignCenter)
            v.addWidget(note_label)
        else:
            no_schedule = QLabel("No schedule set. Edit your driver profile to set regular commute times.")
            no_schedule.setStyleSheet("color:#888; font-style:italic;")
            no_schedule.setAlignment(Qt.AlignCenter)
            v.addWidget(no_schedule)

        return f

    # ---------- Main Actions (driver-specific but same styling) ----------
    def _create_main_actions_driver(self):
        f = QFrame(); f.setStyleSheet("QFrame { background:#fef7f7; border:2px solid #670f0f; border-radius:12px; padding:20px; }")
        v = QVBoxLayout(f)
        t = QLabel("Driver Controls"); t.setFont(QFont("Arial", 14, QFont.Bold)); t.setStyleSheet("color:#670f0f;"); v.addWidget(t)

        row = QHBoxLayout()

        self.online_btn = QPushButton("Go Online ✅"); self.online_btn.setMinimumHeight(60)
        self.online_btn.setStyleSheet("QPushButton { background:#28a745; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.online_btn.clicked.connect(self._go_online) #when the button is clicked, emit a signal that will run the function _go_online
        row.addWidget(self.online_btn)

        self.offline_btn = QPushButton("Go Offline ⛔"); self.offline_btn.setMinimumHeight(60)
        self.offline_btn.setEnabled(False)
        self.offline_btn.setStyleSheet("QPushButton { background:#6c757d; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }"
                                       "QPushButton:disabled { background:#ccc; color:#666; }")
        self.offline_btn.clicked.connect(self._go_offline)  #when the button is clicked, emit a signal that will run the function _go_offline
        row.addWidget(self.offline_btn)

        self.view_requests_btn = QPushButton("View Requests 📥"); self.view_requests_btn.setMinimumHeight(60)
        self.view_requests_btn.setEnabled(False)
        self.view_requests_btn.setStyleSheet("QPushButton { background:#0069d9; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }"
                                             "QPushButton:disabled { background:#ccc; color:#666; }")
        self.view_requests_btn.clicked.connect(self._view_requests)  #when the button is clicked, emit a signal that will run the function _view_requests
        row.addWidget(self.view_requests_btn)

        self.chat_btn = QPushButton("Chat 💬"); self.chat_btn.setMinimumHeight(60)
        self.chat_btn.setEnabled(False)
        self.chat_btn.setStyleSheet("QPushButton { background:#0069d9; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }"
                                     "QPushButton:disabled { background:#ccc; color:#666; }")
        self.chat_btn.clicked.connect(self._open_chat)  #when the button is clicked, emit a signal that will run the function _open_chat
        row.addWidget(self.chat_btn)

        self.end_ride_btn = QPushButton("End Current Ride"); self.end_ride_btn.setMinimumHeight(60)
        self.end_ride_btn.setEnabled(False)
        self.end_ride_btn.setStyleSheet("QPushButton { background:#dc3545; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }"
                                        "QPushButton:disabled { background:#ccc; color:#666; }")
        self.end_ride_btn.clicked.connect(self._end_current_ride)  #when the button is clicked, emit a signal that will run the function _end_current_ride
        row.addWidget(self.end_ride_btn)

        v.addLayout(row)

        self.status_label = QLabel("You are offline"); self.status_label.setAlignment(Qt.AlignCenter) #default status label at the center of the main actions block frame
        self.status_label.setStyleSheet("color:#999; margin-top:10px;")
        v.addWidget(self.status_label)
        return f

    # ---------- Secondary Actions (same look) ----------
    def _create_secondary_actions_driver(self):
        frame = QFrame()
        frame.setStyleSheet("QFrame { background-color: white; border: 2px solid #670f0f; border-radius: 15px; padding: 20px; }")
        v = QVBoxLayout(frame)
        t = QLabel("Shortcuts"); t.setFont(QFont("Arial", 14, QFont.Bold)); t.setStyleSheet("color:#670f0f;"); v.addWidget(t)

        shortcuts = QHBoxLayout() #so the buttons sit in one line
        for text, func in [
            #the button (text that it shows, function it runs when clicked and signal is emitted)
            ("Edit Driver Profile", self._edit_driver_profile),
            ("History", self._show_history),
            ("Back to User Mode", self._back_to_user),
        ]:
            btn = QPushButton(text)
            btn.setStyleSheet(
                "QPushButton { background-color: #670f0f; color: white; border-radius: 8px; padding: 10px 20px; font-size: 11pt; font-weight: bold; }"
                "QPushButton:hover { background-color: #8a1414; }" #changes color when hovering over it
            )
            btn.clicked.connect(func) #run the function when "clicked" signal is emitted
            shortcuts.addWidget(btn)
        shortcuts.addStretch(1) #flexible empty space
        v.addLayout(shortcuts) #add that row of button to the parent layout
        return frame

    def _edit_driver_profile(self):
        #Open dialog to edit driver profile
        from setup_driver import DriverSetupDialog
        dlg = DriverSetupDialog(self.username, self)
        if dlg.exec_() == QDialog.Accepted:
            # Refresh the schedule widget to show updated profile
            self._refresh_schedule()
            QMessageBox.information(self, "Profile Updated", "Your driver profile has been updated successfully!")

    def _refresh_schedule(self):
        #refresh the schedule widget after profile update
        # Remove old schedule widget
        self.main_layout.removeWidget(self.schedule_widget)
        self.schedule_widget.deleteLater() #delete it when it is safe

        # Create and insert new schedule widget at same position (index 3, after map and weather)
        self.schedule_widget = self._create_schedule_widget() #with the new and edited info
        self.main_layout.insertWidget(3, self.schedule_widget) #add the new widget
        #addWidget puts the widget at the end of the layout. insertWidget, we set the position. here we set index 3 after map and weather widgets

    def _show_history(self):
        """Display ride history in a scrollable dialog."""
        history = backend_client.get_history(self.username)

        if not history:
            QMessageBox.information(self, "Ride History", "No ride history found.")
            return

        # Create custom dialog with scroll
        dialog = QDialog(self)
        dialog.setWindowTitle("Ride History")
        dialog.setMinimumSize(500, 400)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel(f"Found {len(history)} rides")
        title.setStyleSheet("font-size: 16px; font-weight: bold; padding: 10px;")
        layout.addWidget(title)

        # Scrollable area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")

        # Content widget
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(10)

        for ride in history:
            ride_id = ride.get('request_id', '?')
            status = ride.get('status', '?')
            role = ride.get('role', '?')
            with_user = ride.get('with_user', 'N/A')
            time = ride.get('time', '?')
            city = ride.get('city', '?')
            dest = ride.get('destination', '?')
            date = ride.get('date', '?')
            rating_info = ride.get('rating')

            # Create card for each ride
            card = QFrame()
            card.setFrameShape(QFrame.StyledPanel)
            card.setStyleSheet("""
                QFrame {
                    background-color: white;
                    border: 1px solid #ddd;
                    border-radius: 5px;
                    padding: 10px;
                }
            """)

            card_layout = QVBoxLayout(card)

            # Header
            header = QLabel(f"<b>#{ride_id} - {status.upper()}</b>")
            header.setStyleSheet("font-size: 14px; color: #670f0f;")
            card_layout.addWidget(header)

            # Details
            details = QLabel(
                f"<b>Role:</b> {role} | <b>With:</b> {with_user}<br>"
                f"<b>Route:</b> {city} at {time} → {dest}<br>"
                f"<b>Date:</b> {date}"
            )
            details.setWordWrap(True)
            card_layout.addWidget(details)

            # Rating (if this ride has been rated)
            if status == "completed" and rating_info:
                rating_val = rating_info.get("rating", 0)
                rater = rating_info.get("rater_name", "Someone")
                comment = rating_info.get("comment", "")
                stars = "⭐" * rating_val
                rating_text = f"<b>Rating by {rater}:</b> {stars} ({rating_val}/5)"
                if comment:
                    rating_text += f"<br><i>\"{comment}\"</i>"
                rating_lbl = QLabel(rating_text)
                rating_lbl.setStyleSheet("color: #28a745; margin-top: 5px;")
                card_layout.addWidget(rating_lbl)

            content_layout.addWidget(card)

        content_layout.addStretch()
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #670f0f;
                color: white;
                padding: 8px;
                border-radius: 5px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #8a1414;
            }
        """)
        layout.addWidget(close_btn)

        dialog.exec_()

    # ---------- Driver actions ----------
    def _go_online(self):
        #Set driver status to online/available
        # Send GO_ONLINE command to server (JSON)
        success, message = backend_client.go_online(self.username)

        if success:
            # Success - update UI
            self.online_btn.setEnabled(False) #now we can't click the go online button anymore because it's already running
            self.offline_btn.setEnabled(True) #but we can click the go offline button because it's no longer running once we're online
            self.view_requests_btn.setEnabled(True) #since we're online, we're receiving requests and so we can see them
            self.status_label.setText("You are ONLINE. Waiting for ride requests…") #update the status label in the lower center
            self.status_label.setStyleSheet("color:#28a745; font-weight:bold;")
        else:
            # Failed - show error
            QMessageBox.warning(self, "Error", f"Failed to go online:\n{message}")
            print(f"GO_ONLINE failed: {message}")

    def _go_offline(self):
        #Set driver status to offline/unavailable
        # Send GO_OFFLINE command to server (JSON)
        success, message = backend_client.go_offline(self.username)

        # Update UI regardless of response (offline is less critical)
        self.online_btn.setEnabled(True) #now we can click the go online button because it's already running
        self.offline_btn.setEnabled(False) #but we can't click the go offline button anymore because it's already running once we're offline
        self.view_requests_btn.setEnabled(False) #since offline -> no longer receiving requests. this button has no point
        self.end_ride_btn.setEnabled(False) #cannot end ride in offline mode
        self.status_label.setText("You are offline") #update status label in the lower center
        self.status_label.setStyleSheet("color:#999;")

        if success:
            print(f"GO_OFFLINE success: {message}")
        else:
            print(f"GO_OFFLINE response: {message}")

    def _view_requests(self):
        self.ride_was_canceled = False  # Reset flag before showing dialog
        dlg = ViewRequestsDialog(self.username, self) #open the requests page dialog
        result = dlg.exec_()

        # Check if ride was canceled while dialog was open
        if self.ride_was_canceled:
            print("[Driver] Ride was canceled during dialog, skipping UI update")
            return

        if result == QDialog.Accepted:
            # Driver accepted a ride, update UI
            # The dialog should pass back the request ID and passenger name
            # For now, we'll retrieve it from the dialog
            if hasattr(dlg, 'accepted_request_id'):
                self.current_request_id = dlg.accepted_request_id
                self.current_passenger = dlg.accepted_passenger

            # Check again if ride was canceled (could have happened right after accept)
            if self.ride_was_canceled:
                print("[Driver] Ride was canceled after accept, skipping UI update")
                return

            self.end_ride_btn.setEnabled(True) #since a ride has been accepted, we can now end ride when it is over
            self.end_ride_btn.setStyleSheet("QPushButton { background:#670f0f; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

            self.chat_btn.setEnabled(True) #we can now chat with the passenger since he now exists
            self.chat_btn.setStyleSheet("QPushButton { background:#670f0f; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

            self.view_requests_btn.setEnabled(False)  # Can't accept more while on a ride
            self.view_requests_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

            self.status_label.setText(f"🚗 Active ride with {self.current_passenger or 'passenger'}") #update status label to show that we have a ride taken
            self.status_label.setStyleSheet("color:#0069d9; font-weight:bold;")

            # Open chat window automatically and send SET_CONTACT to backend
            self._setup_chat_server()
            # Auto-open chat window so passenger can connect
            QTimer.singleShot(200, self._open_chat)  # Small delay to ensure server is ready. 200ms

    def _setup_chat_server(self):
        """Setup P2P chat server and send contact to backend."""
        # Use temporary connection for SET_CONTACT
        # This is safe because it doesn't LOGIN, so won't interfere with persistent listener
        import time
        time.sleep(0.1)  # Small delay to let things settle
        success, message = backend_client.set_contact(self.username, self.chat_port)
        print(f"SET_CONTACT response: {message}")

    def _open_chat(self):
        #open P2P chat window (driver as server)
        if not self.current_passenger:
            QMessageBox.warning(self, "No Passenger", "No active ride. Accept a ride request first.")
            return

        if self.chat_window and self.chat_window.isVisible(): #if it's open (exists) and visible (not closed/hidden)
            self.chat_window.raise_() #bring the window to the top of any other overlapping windows
            self.chat_window.activateWindow() #make it the current main active window
            return

        self.chat_window = P2PChatWindow( #open a chat window with these parameters
            self.username,
            role="driver",
            port=self.chat_port,
            parent=None  #No parent to avoid thread issues
        )
        self.chat_window.show() #show the window

    def _end_current_ride(self):
        #End the current ride
        if not self.current_request_id:
            QMessageBox.warning(self, "Error", "No active ride to end.")
            return

        # Confirm with driver
        reply = QMessageBox.question(
            self,
            "End Ride",
            f"End ride with {self.current_passenger}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return #don't end the ride

        # else send END_RIDE command to backend
        success, message = backend_client.end_ride(self.username, self.current_request_id)

        if success:
            # Store current passenger before resetting
            completed_request_id = self.current_request_id
            completed_passenger = self.current_passenger

            # Reset state
            self.current_request_id = None
            self.current_passenger = None

            # Update UI
            self.end_ride_btn.setEnabled(False) #no ride to end anymore
            self.chat_btn.setEnabled(False) #no passenger to chat with anymore
            self.view_requests_btn.setEnabled(True) #can view requests now that he is free
            self.status_label.setText("You are ONLINE. Waiting for ride requests…")
            self.status_label.setStyleSheet("color:#28a745; font-weight:bold;")

            # Close chat window if open
            if self.chat_window:
                self.chat_window.close()
                self.chat_window = None

            # Show rating dialog for driver to rate passenger
            from rating_dialog import RatingDialog
            rating_dlg = RatingDialog(
                self.username,
                completed_request_id,
                completed_passenger,
                role="driver",
                parent=self
            )
            # Refresh rating after dialog closes (in case passenger rated us)
            rating_dlg.rating_submitted.connect(self.refresh_rating)
            rating_dlg.exec_()
            # Also refresh rating after dialog closes even if rating wasn't submitted
            # (passenger might have rated us during the ride)
            QTimer.singleShot(500, self.refresh_rating)
        else: #if anything fails
            QMessageBox.warning(self, "Error", f"Failed to end ride:\n{message}")

    # ---------- Notification Handlers ----------
    def _on_new_request_notification(self, data):
        #is called automatically whenever the notification listener thread receives a "new_request" message from the server
        #Handle real-time notification of new ride request
        request_id = data.get("id", "?") 
        passenger = data.get("from", "Unknown")
        area = data.get("area", "?")
        time = data.get("time", "?")
        #data is a dictionary containing details about the ride request
        #in case of missing information, fill with this so we don't get any errors ^

        # Show popup notification
        QMessageBox.information(
            self,
            "New Ride Request!",
            f"New ride request from {passenger}\n\n"
            f"Request ID: {request_id}\n"
            f"Area: {area}\n"
            f"Time: {time}\n\n"
            f"Click 'View Requests' to accept."
        ) #get the actual information

        # Update status label
        self.status_label.setText(f"New request #{request_id} available!")
        self.status_label.setStyleSheet("color:#ff6b00; font-weight:bold;")

    def _on_ride_canceled_notification(self, data):
        """Handle notification when passenger cancels the ride."""
        by_user = data.get("by", "Unknown")
        request_id = data.get("request", "?")

        # Set flag to prevent UI updates in _view_requests
        self.ride_was_canceled = True

        #close any open message boxes (force close dialogs)
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QMessageBox):
                widget.close()

        # Close chat window if open
        if self.chat_window:
            self.chat_window.close()
            self.chat_window = None

        # Reset UI immediately
        self.status_label.setText("You are ONLINE. Waiting for ride requests…")
        self.status_label.setStyleSheet("color:#28a745; font-weight:bold;")

        #disable and reset chat button style
        self.chat_btn.setEnabled(False)
        self.chat_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

        #disable and reset end ride button style
        self.end_ride_btn.setEnabled(False)
        self.end_ride_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

        # Re-enable view requests button
        self.view_requests_btn.setEnabled(True)
        self.view_requests_btn.setStyleSheet("QPushButton { background:#670f0f; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

        # Clear current ride info
        self.current_request_id = None
        self.current_passenger = None

        # Show notification AFTER resetting UI (non-blocking way using timer)
        QTimer.singleShot(100, lambda: QMessageBox.information(
            self,
            "Ride Canceled",
            f"{by_user} has canceled ride #{request_id}."
        ))

    def _on_connection_lost(self):
        #Handle loss of notification connection
        print("[Driver] Notification connection lost - attempting reconnect")

        # Try to reconnect the notification listener
        if self.listener:
            self.listener.stop()
            self.listener = None

        # Wait a second and reconnect
        QTimer.singleShot(1000, self._reconnect_listener)

    def _reconnect_listener(self):
        #Reconnect the notification listener
        try:
            print("[Driver] Reconnecting notification listener...")
            self.listener = NotificationListener(self.username) #recreate an instance of NotificationListener and passes the username to it
            #assigns it to self.listener to replace the old one
            self.listener.new_request.connect(self._on_new_request_notification, Qt.QueuedConnection)
            #connects the listener’s new_request signal to your UI handler _on_new_request_notification
            #Qt.QueuedConnection ensures the slot runs in the main GUI thread, even though the listener runs in a background thread
            self.listener.ride_canceled.connect(self._on_ride_canceled_notification, Qt.QueuedConnection) #same idea, but for a “ride was canceled” event
            self.listener.connection_lost.connect(self._on_connection_lost, Qt.QueuedConnection) #If the listener detects that the connection to the server is lost, it emits connection_lost
            #run _on_connection_lost
            self.listener.start() #starts the listener thread
            print("[Driver] Notification listener reconnected")
        except Exception as e: #if anything fails
            print(f"[Driver] Failed to reconnect listener: {e}")
            # Try again in 5 seconds (larger wait time)
            QTimer.singleShot(5000, self._reconnect_listener)

    def closeEvent(self, event):
        #Stop listener when window closes
        if self.listener:
            self.listener.stop()
        super().closeEvent(event)

    # ---------- Navigation ----------
    def _back_to_user(self):
        # Lazy-import to avoid circular import at module import time
        from users_page import User

        # Stop listener before closing
        if self.listener:
            self.listener.stop()

        self.close() #close driver page
        user = User(self.username, self.password) if self.password else User(self.username) 
        user.show() #open the user page
        user.raise_() #bring it to top of any overlapping windows
        user.activateWindow() #make it the main active window
        self._user_window = user  # keep ref to avoid GC

#test
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Arial", 10))
    win = Driver("driver_account")
    win.show()
    sys.exit(app.exec_())
