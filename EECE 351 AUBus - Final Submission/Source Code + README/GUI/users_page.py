import sys, os, math
from PyQt5.QtCore import Qt, QTime, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QComboBox, QTimeEdit, QTextEdit,
    QMessageBox, QDialog, QScrollArea, QFrame, QCheckBox, QListView
)
  #QApplication--> amin application objects 
    #QMainWinodw--> this is the toplevel window 
    #QWidget--> all UI objects, widgets
    #QPushButton--> clickable button widget
    #QLineEdit--> single-line text input field
    #QComboBox--> dropdown selection box
    #QMessageBox--> pop-up dialog for messages
    # QFrame--> Container with visible frame/border
    # QCheckbox--> # Checkbox for boolean on/off choices--> for carpool karaoke option
from PyQt5.QtGui import QFont, QPixmap

from setup_driver import DriverSetupDialog
from drivers_page import Driver
from chat_window import P2PChatWindow
from notification_listener import NotificationListener  #helper module to talk to the server (request ride, cancel, get history, etc.).

import backend_client #talks to backend  through backend_client to : request ride, cancel ride, read history, get rating, check if user has driver profile

# trying to import a web engine for map display on user page; what lets the app show a web-based map inside our window ( makes http requests to interpret like a normal browser55)
try:
    from PyQt5.QtWebEngineWidgets import QWebEngineView
    WEB_OK = True #if the import works -> WEB_OK is set to True, meaning: Web engine is available, we can use QWebEngineView.
except Exception:
    WEB_OK = False #if the import fails -> WEB_OK is False, meaning: “No web engine; don’t try to use browser-like widgets.”



# function that allows us to load a logo into the web page by returning a path to the logo OR none if logo not found
def resolve_logo_path(filename="aub_logo_2.png"):
    candidates = [] #for now empty array of possible locations for the logo
    script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    #sys.argv[0] -> the filename/path of the script you are currently running
    #os.path.abspath() gives full address of the file on the machine used; converts that to a full absolute path (e.g. Users/..../GUI/drivers_page.py)
    #os.path.dirname() removes the filename -> leaves only the folder path, folder where our script is 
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


# implementing the haversine formula to get distance between two GPS points ( between user and driver )
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0 # earth radius in km
    dlat = math.radians(lat2 - lat1) #degrees to radians
    dlon = math.radians(lat2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         (math.sin(dlon / 2) ** 2)) #haversine formula
    return 2 * R * math.asin(math.sqrt(a)) # returns final distance in km


def eta_minutes_kph_km(dist_km, kph=25.0):
    if kph <= 0:
        return 999#invalid or huge distance
    return int(round((dist_km / kph) * 60)) # getting time in hours


class HelpWidget(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AUBus Help Section")  # what shows up at top of widget as title/ task bar title
        self.setModal(True) # use setModal so  that when you've clicked on help widget, you can't click on any other widget and interact with them
        self.setMinimumSize(600, 600)# when you click on help, the initial size of the window that appears is 600 pxls *600 pxls
        layout = QVBoxLayout(self) #  if i add something, it appears underneath previously added ; stacks widgets top to bottom
        title = QLabel("Welcome to AUBus Help Section: here's all you need to know!")#  creating label called title
        title.setAlignment(Qt.AlignCenter)# center our label--> through Qt.AlignCenter 
        title.setFont(QFont("Arial", 14, QFont.Bold))#  instance of QLabel. setFont(family, size, weight)
        title.setStyleSheet("color: #670f0f; margin: 12px;")# determines color of the label text+ margin ( space btw text and whats around it, cant put any element less than 12 px away), 
        layout.addWidget(title)# add the new widget to the page so title shows on our help page
        scroll = QScrollArea()# to turn it into a scrollable page
        scroll.setWidgetResizable(True)# can resize the QScrollArea to stretch/shrink its inner widget to match the visible area (the viewport). When the content becomes longer than the viewport, scrollbars appear; when you resize the window, the content widens/narrows with it.
        content = QWidget() #creating a widget called widget that we will add to a new layout 
        v = QVBoxLayout(content)
# v.qvboxlayout(content) == layout will be tht of content, content's layout will be vertical...content owns layout so you cant add anything to layout without adding it to content
# v.addWidget(content)= v already has its layout defined, you just add content to the preexisting layout ; content the layout of v ; can add multiple widgets to layout v

        help_text = QTextEdit()# creating a text box
        help_text.setReadOnly(True)
        help_text.setStyleSheet("QTextEdit { background-color: #ffffff; border: 3px solid #670f0f; border-radius: 12px; font-size: 10pt; padding: 10px; }")
        help_text.setHtml("""
    <h2 style='color:#670f0f;'>AUBus User's Guide 🔭</h2>
    <div style="height:10px;"></div>
    <h3 style='color:#670f0f;'>Weather Details ☁️</h3>
    <p>Type in your area to get the weather details of the day.
       Click the "refresh weather" button to get current weather data
       (temperature, wind).</p>

    <h3 style='color:#670f0f;'>Request a ride 🚗</h3>
    <p><b>How to use:</b> Click the "Request a Ride" button then fill the following sections:</p>
    <ul>
      <li><b>Direction 🔄:</b> Specify if your ride is to or from AUB by clicking on the appropriate option in the dropdown widget.</li>
      <li><b>Day 🗓️:</b> Select the day your ride will take place on (click on appropriate day in drop-down menu).</li>
      <li><b>Your city:</b> Type in the area/city your driver will pick you up from (e.g. Hamra, Verdun...).</li>
      <li><b>Your location (Pickup) 📜:</b> Provide the driver with additional information regarding your location such as main streets, any prominent landmark nearby without giving your specific building name and private information.</li>
      <li><b>AUB Destination 📍:</b> Select which campus gate you want to be dropped off at.</li>
      <li><b>Pickup Time ⏰:</b> Set the time for your pickup request.</li>
      <li><b>Karaoke Carpool 🎤:</b> Check this box if you would like an animated ride to campus filled with singing and fun!</li>
      <li><b>Driver Selection (Optional):</b> You may see the list of drivers registered on AUBus by clicking on the "Browse Drivers" button.
          If you want to search for drivers in your specific area, use the drop-down menu at the top of the window and select your area of choice.
          Click "refresh". You may select a specific driver accordingly.</li>
    </ul>
                       

<p> Once you submit a request (whether you select the driver or a driver is assigned to you), if the driver accepts your request, you will receive a notification with pickup and driver information( e.g. Driver: Johnny Brian, Car Model: Toyata x, Estimated arrival: 17:10, rating: ⭐⭐⭐).</p>
                          <p> If you select a speciifc driver, they can choose to not accept your request. If so, please select another driver or you will be assigned a driver in your area by submitting request</p>
                             </ul>
<h3 style='color:#670f0f;'> Chat with Driver 💬 </h3>
<p>Click on Chat with Driver button:  When a driver accepts your request, you can chat with him to give him additional information on your whereabout, ask for live updates ... You can communicate through text messages, voice memos and pictures/videos</p>
      <h3 style='color:#670f0f;'> Rate Ride ⭐</h3>
                          <p> Once your ride is over, rate your experience (1-5 stars) by clicking on the stars that appear on your screen. You may also add a comment if deemed necessary.</p>

        
   <h3 style='color: #670f0f;'> Cancel Ride ❌ </h3>
        <p>If you need to cancel your ride request:</p>
        <ul>
            <li>Click "Cancel Ride" button</li>
            <li>The driver will be notified automatically</li>
        </ul>       

        
  
    <h3 style='color: #670f0f;'> History Details 📜</h3>
        <p>View your past rides from the last month including:</p>
        <ul>
            <li>Pickup and destination locations</li>
            <li>Ride times and dates</li>
            <li>Ride status (completed/canceled)</li>
            <li>Driver information</li>
        </ul>
    <h3 style='color: #670f0f;'> Let's make this experience better !💡</h3>
        <ul>
            <li>Respect your driver and classmates carpooling with you by being punctual - arrive at pickup location on time</li>
            <li>Only chat with driver if necessary</li>
            <li>Rate your driver to help us improve students' AUBus experience</li>
            <li>Cancel in advance if and when possible</li>
            <li> Your avergae rating will appear at the top of your screen. This rating is shared with your drivers so please make sure to make this carpooling experience enjoyable for yoru driver , fellow users and yourself.</li>           
        </ul>
        """)

        # we want the content to appear as an html page ;<ul> undordered list so no n'1, 2,3; li inside ul, it means this is an element /li where element ends  <li>== listing,</li> = end list ; <b>= bold; </b>end bold
       # h == header h1--3 sizes, h1 being largest; p = normal text; <i> == italics; / == ending 
       #style='color:#670f0f--> if i want a style need to mention it before the content
       # if href for making a link, if i am referencing something in a button, saying that if i press this. take me to this referene/page
       
        v.addWidget(help_text) # adding this text box to our new layout; adding widgets only to layout 
        content.setLayout(v)# content is everything that is in the layout v
        scroll.setWidget(content)# adding it a scrollable page
        layout.addWidget(scroll)#If you did v.addWidget(content) instead: content would not be inside a QScrollArea, so no scrollbars.

#The dialog would try to grow to fit the content, which is not what you want.

# content is a widget, when you add elements, you add them to the content widget so text added to content widget, evr time u add elements to content, it follows the rules of layout v( vertically inserted here) 
    
        close_btn = QPushButton("Close") # need to be able to exit my help window so add a close button type pushbutton
        close_btn.setStyleSheet("QPushButton { background-color: #670f0f; color: white; border-radius: 10px; padding: 8px 26px; font-size: 12pt; }")
        close_btn.clicked.connect(self.accept); layout.addWidget(close_btn, alignment=Qt.AlignCenter)
        # Add the close button to the main layout and center it horizontally
# .clicked= signal when button is pressed, .connect= connects the signal to a callable function which is accept here. accept when called, closes the widget ; accept is in QDilaog so no need to define it's function.


class WeatherService:
    # Default coordinates for common cities
    CITIES = {# dictionary mapping city names to coordinates ( lat, lon); users think in city names so easier to get coordinates this way
        "Beirut":  (33.8938, 35.5018), #city name: (latitude, longitude) coordinates
        "Saida":   (33.5606, 35.3981),
        "Tripoli": (34.4333, 35.8442),
    }

    def _geocode_city(self, city): #helper function to turn a city name into coordinates
        #get coordinates for any city using Nominatim API (free OpenStreetMap geocoding)
        try:
            import requests # HTTP library for making web requests
            # use Nominatim for free geocoding, Make HTTP GET request to Nominatim API
            r = requests.get( #response is stored in r. sends a GET request to the API of URL: 
                "https://nominatim.openstreetmap.org/search",  #this is the URL
                params={"q": city, "format": "json", "limit": 1}, #with these parameters
                # q is search for the city, we want a JSON response, return only the best one (limit = 1)
                headers={"User-Agent": "AUBus-App"}, #sets the AUBus app as the user_agent, identifies our app
                timeout=5, #raise an error if no response in 5 seconds
            )
            results = r.json() #converts the HTTP response body to Python objects from JSON
            if results: # if we get any results, extract latitude and longitude from the first result in results dictionary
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
#setStudent function moves the student marker to the new coords and recenters the map on the driver with zoom 12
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
var student=L.marker([33.8938,35.5018]).addTo(map).bindPopup('Student');
var routeLayer=null;
var destMarker=null;

function setStudent(lat,lon){student.setLatLng([lat,lon]);map.setView([lat,lon],12);}

function showRoute(startLat,startLon,endLat,endLon){
  // Clear existing route
  if(routeLayer){map.removeLayer(routeLayer);}
  if(destMarker){map.removeLayer(destMarker);}

  // Add destination marker
  destMarker=L.marker([endLat,endLon]).addTo(map).bindPopup('Destination');

  // Fetch route from OSRM (free routing service)
  var url='https://router.project-osrm.org/route/v1/driving/'+startLon+','+startLat+';'+endLon+','+endLat+'?overview=full&geometries=geojson';

  fetch(url)
    .then(response=>response.json())
    .then(data=>{
      if(data.code==='Ok'&&data.routes.length>0){
        var route=data.routes[0];
        var coords=route.geometry.coordinates.map(c=>[c[1],c[0]]);

        // Draw route
        routeLayer=L.polyline(coords,{color:'#670f0f',weight:4,opacity:0.7}).addTo(map);

        // Fit bounds to show full route
        var bounds=L.latLngBounds([[startLat,startLon],[endLat,endLon]]);
        map.fitBounds(bounds,{padding:[50,50]});

        // Show ETA info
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
</script></body></html>"""


class MapWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        self.page_loaded = False # Track if HTML page has finished loading
        self.pending_call = None # Store calls made before page loads
        if WEB_OK: # If QWebEngineView is available, create web view widget, a small web browser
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
        if self.pending_call: # Check if there's a pending call that was made before page loaded
            lat, lon = self.pending_call #unpack his coordinated
            self.view.page().runJavaScript(f"setStudent({lat},{lon});") #run the javascript function setStudent inside the web page
            self.pending_call = None #clear the pending call since we just used it

    def set_student(self, lat, lon, zoom=12):
        #updates student's psotion on the map
        if WEB_OK: #if web engine is available
            if self.page_loaded:# page is ready so we call the java function
                self.view.page().runJavaScript(f"setStudent({lat},{lon});")
            else:
                # Store the call to execute after page loads
                self.pending_call = (lat, lon)

    def show_route(self, start_lat, start_lon, end_lat, end_lon):
        #Display route from start to end with ETA
        # - Draws route on map
        #Shows distance and ETA info
        if WEB_OK and self.page_loaded:
            self.view.page().runJavaScript(
                f"showRoute({start_lat},{start_lon},{end_lat},{end_lon});" #runs the showRout from LEAFLET_HTML with these parameters
            )


    def clear_route(self):
        #Clear the displayed route
        if WEB_OK and self.page_loaded:
            self.view.page().runJavaScript("clearRoute();") #runs clearRoute from LEAFLET_HTML


# Common location coordinates in Beirut area
LOCATION_COORDS = {
    # AUB Gates and Buildings
    "AUB Main Gate": (33.8978, 35.4803),
    "AUB IC Gate": (33.8994, 35.4823),
    "AUB College Hall": (33.8991, 35.4801),
    "AUB Business Gate": (33.8965, 35.4789),
    "AUB Science Building": (33.9001, 35.4812),
    "AUB Medical Gate": (33.9012, 35.4798),
    "AUB Hostler Gate": (33.8956, 35.4795),
    # Common Beirut areas
    "Hamra": (33.8957, 35.4816),
    "Verdun": (33.8736, 35.4861),
    "Achrafieh": (33.8886, 35.5166),
    "Ras Beirut": (33.8978, 35.4803),
    "Downtown": (33.8959, 35.5034),
}


class RequestRideDialog(QDialog):
    """
    Dialog window for passengers to request a ride.
    
    Collects information:
    - City and pickup location
    - Destination (AUB gate)
    - Pickup time
    - Karaoke preference
    
    Emits a signal when user submits the request.
    """
    ride_requested = pyqtSignal(dict)
     # defining our own signa;;
    # pyqtSignal(dict) creates signal that carries a dictionary that other parts of the program can connect to and receive data from
    def __init__(self, username, parent=None):
        super().__init__(parent); self.username = username
        self.selected_driver = None  # For manual driver selection
        # setModal(True): block other windows until we close this one
        self.setWindowTitle("Request a Ride"); self.setModal(True); self.setMinimumSize(650, 700)
        vroot = QVBoxLayout(self)
        title = QLabel("Request Your Ride"); title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont("Arial", 14, QFont.Bold)); title.setStyleSheet("color:#670f0f; margin:12px;")
        vroot.addWidget(title)
        #creating scroll area
        scroll = QScrollArea(); scroll.setWidgetResizable(True); vroot.addWidget(scroll)
        content = QWidget(); f = QVBoxLayout(content)

        box = QFrame(); box.setStyleSheet("QFrame { background:#fff; border:2px solid #670f0f; border-radius:12px; padding:16px; }")
        form = QVBoxLayout(box)

        # Direction selection
        form.addWidget(QLabel("🔄 Direction:"))
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(["To AUB", "From AUB"])
        view = QListView()
        view.setStyleSheet("""
            QListView::item {
                padding: 4px 8px;
            }
            QListView::item:hover {
                background-color: #fff5f5;
                color: #000000;
            }
            QListView::item:selected {
                background-color: #ffe0e0;
                color: #000000;
            }
        """)

        self.direction_combo.setView(view)
        self.direction_combo.setStyleSheet("""
            QComboBox {
                background: #ffffff;
                color: #333;
            }
        """)
        self.direction_combo.currentTextChanged.connect(self._update_labels)
        form.addWidget(self.direction_combo)

        # Day selection
        form.addWidget(QLabel("📅 Day:"))
        self.day_combo = QComboBox() #dropdown selection box
        self.day_combo.addItems(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
        view = QListView()
        view.setStyleSheet("""
            QListView::item {
                padding: 4px 8px;
            }
            QListView::item:hover {
                background-color: #fff5f5;
                color: #000000;
            }
            QListView::item:selected {
                background-color: #ffe0e0;
                color: #000000;
            }
        """)

        self.day_combo.setView(view)
        self.day_combo.setStyleSheet("""
            QComboBox {
                background: #ffffff;
                color: #333;
            }
        """)
        form.addWidget(self.day_combo)

        form.addWidget(QLabel("🏙️ Your City:"))
        self.city_edit = QLineEdit(); self.city_edit.setPlaceholderText("e.g., Beirut"); form.addWidget(self.city_edit)

        # Create widgets for pickup and destination
        self.pickup_label = QLabel("📌 Pickup Area:")
        self.pickup_details = QLineEdit(); self.pickup_details.setPlaceholderText("e.g. Hamra, Verdun")

        self.dest_label = QLabel("🎯 Destination:")
        self.destination_combo = QComboBox()
        self.destination_combo.addItems([
            "Select destination...", "AUB Main Gate", "AUB IC Gate", "AUB College Hall",
            "AUB Business Gate", "AUB Science Building", "AUB Medical Gate", "AUB Hostler Gate"
        ])
        view = QListView()
        view.setStyleSheet("""
            QListView::item {
                padding: 4px 8px;
            }
            QListView::item:hover {
                background-color: #fff5f5;
                color: #000000;
            }
            QListView::item:selected {
                background-color: #ffe0e0;
                color: #000000;
            }
        """)

        self.destination_combo.setView(view)
        self.destination_combo.setStyleSheet("""
            QComboBox {
                background: #ffffff;
                color: #333;
            }
        """)

        # Store the layout and insertion point for dynamic swapping
        self.form_layout = form
        self.location_insert_index = form.count()

        # Add placeholders that will be replaced
        form.addWidget(self.pickup_label)
        form.addWidget(self.pickup_details)
        form.addWidget(self.dest_label)
        form.addWidget(self.destination_combo)

        form.addWidget(QLabel("🕐 Pickup Time:"))
        self.time_edit = QTimeEdit(); self.time_edit.setDisplayFormat("HH:mm"); self.time_edit.setTime(QTime.currentTime()); form.addWidget(self.time_edit)

        self.karaoke_checkbox = QCheckBox("🎤 Karaoke Carpool (music)"); form.addWidget(self.karaoke_checkbox)

        # Driver selection section
        driver_section = QFrame()
        driver_section.setStyleSheet("QFrame { background:#f0f8ff; border:1px solid #670f0f; border-radius:8px; padding:10px; margin-top:10px; }")
        driver_layout = QVBoxLayout(driver_section)
        driver_header = QLabel("<b>Driver Selection (Optional)</b>")
        driver_header.setStyleSheet("color:#670f0f;")
        driver_layout.addWidget(driver_header)

        driver_row = QHBoxLayout()
        self.driver_label = QLabel("Automatic matching")
        self.driver_label.setStyleSheet("color:#666; font-style:italic;")
        driver_row.addWidget(self.driver_label)
        driver_row.addStretch()

    #browse driver
        browse_btn = QPushButton("Browse Drivers")
        browse_btn.setStyleSheet("QPushButton { background-color:#670f0f; color:white; border-radius:6px; padding:6px 15px; font-size:10pt; }")
        browse_btn.clicked.connect(self._browse_drivers)
        driver_row.addWidget(browse_btn)

#clear button
        clear_btn = QPushButton("Clear")
        clear_btn.setStyleSheet("QPushButton { background-color:#999; color:white; border-radius:6px; padding:6px 15px; font-size:10pt; }")
        clear_btn.clicked.connect(self._clear_driver_selection)
        driver_row.addWidget(clear_btn)

        driver_layout.addLayout(driver_row)
        form.addWidget(driver_section)

        f.addWidget(box); f.addWidget(QLabel("Please write the pickup area correctly and beginning with a capital letter")); f.addStretch(1)
        scroll.setWidget(content)

        row = QHBoxLayout(); row.addStretch(1)
        cancel = QPushButton("Cancel"); cancel.clicked.connect(self.reject)
        request = QPushButton("Request Ride"); request.clicked.connect(self.submit_request)
        for b, col in [(cancel,"#999"), (request,"#670f0f")]:
            b.setStyleSheet(f"QPushButton {{ background-color:{col}; color:white; border-radius:12px; padding:10px 30px; font-size:11pt; }}")
        row.addWidget(cancel); row.addWidget(request); vroot.addLayout(row)

        # Initialize labels for default direction
        self._update_labels("To AUB")




    def _update_labels(self, direction):

        """Update pickup/destination labels and swap input fields based on direction."""
        # Remove all 4 widgets from layout
        self.form_layout.removeWidget(self.pickup_label)
        self.form_layout.removeWidget(self.pickup_details)
        self.form_layout.removeWidget(self.dest_label)
        self.form_layout.removeWidget(self.destination_combo)

        if direction == "To AUB":
            # To AUB: pickup = your location (text), destination = AUB gate (combo)
            self.pickup_label.setText("📌 Your Location (Pickup):")
            self.dest_label.setText("🎯 AUB Destination:")

            # Add in correct order
            self.form_layout.insertWidget(self.location_insert_index, self.pickup_label)
            self.form_layout.insertWidget(self.location_insert_index + 1, self.pickup_details)
            self.form_layout.insertWidget(self.location_insert_index + 2, self.dest_label)
            self.form_layout.insertWidget(self.location_insert_index + 3, self.destination_combo)
        else:  # From AUB
            # From AUB: pickup = AUB gate (combo), destination = your location (text)
            self.pickup_label.setText("📌 AUB Location (Pickup):")
            self.dest_label.setText("🎯 Your Destination:")

            # Add in swapped order - combo first, then text
            self.form_layout.insertWidget(self.location_insert_index, self.pickup_label)
            self.form_layout.insertWidget(self.location_insert_index + 1, self.destination_combo)
            self.form_layout.insertWidget(self.location_insert_index + 2, self.dest_label)
            self.form_layout.insertWidget(self.location_insert_index + 3, self.pickup_details)

    def _browse_drivers(self):
        """Open browse drivers dialog when browse driver button clicked"""
        from browse_drivers_dialog import BrowseDriversDialog
        #importing locally browseDriverDialog
        dialog = BrowseDriversDialog(self)
        if dialog.exec_() == QDialog.Accepted: #if accepted, get selected drievr username, save it in self.selected_driver and update label
            driver_username = dialog.get_selected_driver()
            if driver_username:
                self.selected_driver = driver_username
                self.driver_label.setText(f"Selected: <b>{driver_username}</b>")
                self.driver_label.setStyleSheet("color:#670f0f; font-weight:bold;")

    def _clear_driver_selection(self):
        """Clear manual driver selection ; Resets manual selection to automatic matching.."""
        self.selected_driver = None
        self.driver_label.setText("Automatic matching")
        self.driver_label.setStyleSheet("color:#666; font-style:italic;")

    def submit_request(self):
        #validates the inputs by reading user inputs ( must have city, location details, aub gate)
        # creates payload and emits a signal
        city = self.city_edit.text().strip()
        text_field_value = self.pickup_details.text().strip()
        combo_value = self.destination_combo.currentText()
        time_str = self.time_edit.time().toString("HH:mm")
        karaoke = self.karaoke_checkbox.isChecked()
        
        direction = "to_aub" if self.direction_combo.currentText() == "To AUB" else "from_aub"
        day = self.day_combo.currentText()

        if not city: QMessageBox.warning(self,"Invalid Input","Please type your city."); return
        if not text_field_value: QMessageBox.warning(self,"Invalid Input","Please add location details."); return
        if combo_value == "Select destination...": QMessageBox.warning(self,"Invalid Input","Please select an AUB location."); return

        # Map fields to pickup/destination based on direction
        # The UI already swapped them, so we read them according to current direction
        if direction == "to_aub":
            # To AUB: text field is under "Your Location (Pickup)", combo is under "AUB Destination"
            pickup_location = text_field_value
            destination_location = combo_value
        else:
            # From AUB: combo is under "AUB Location (Pickup)", text field is under "Your Destination"
            pickup_location = combo_value
            destination_location = text_field_value

        payload = {
            "username": self.username,
            "city": city,
            "pickup_details": pickup_location,
            "destination": destination_location,
            "time": time_str,
            "karaoke": karaoke,
            "direction": direction,
            "day": day
        }
         
         #payload Connected in User._open_request_dialog() to User._handle_ride_requested().
         

        # Add selected driver if manual selection was made: "driver": selected_driver
        if self.selected_driver:
            payload["driver"] = self.selected_driver

        self.ride_requested.emit(payload)

#show confirmation message
        driver_text = f"\nDriver: {self.selected_driver} (manually selected)" if self.selected_driver else "\nMatching: Automatic"
        QMessageBox.information(self, "Request Sent",
            f"Your ride request has been sent!\n\nDirection: {self.direction_combo.currentText()}\nDay: {day}\nCity: {city}\nPickup: {pickup_location}\nDestination: {destination_location}\nTime: {time_str}{driver_text}")
        self.accept() #clsoe dialog


class User(QMainWindow): #passenger main page
    def __init__(self, username, password=None):
        super().__init__()
        self.username = username
        self.password = password
        self.current_request_id = None
        self.assigned_driver = None
        self.driver_contact = None  # (ip, port) tuple
        self.chat_window = None
        self.weather = WeatherService()
        self.city_coords = self.weather.CITIES
        self.student_pos = self.city_coords["Beirut"]

        # Start notification listener if password provided, start background thread that listens to server pushes
        self.listener = None
        if password:
            self.listener = NotificationListener(username, password)
            # Use QueuedConnection to ensure UI updates happen in main GUI thread
            self.listener.ride_accepted.connect(self._on_ride_accepted_notification, Qt.QueuedConnection)
             #When a push arrives, the listener emits signals which call your handlers:._on_ride_canceled_notification for example
            self.listener.ride_canceled.connect(self._on_ride_canceled_notification, Qt.QueuedConnection)
            self.listener.ride_completed.connect(self._on_ride_completed_notification, Qt.QueuedConnection)
            self.listener.connection_lost.connect(self._on_connection_lost, Qt.QueuedConnection)
            self.listener.start()

        self.setWindowTitle("AUBus - Welcome " + username)
        self.setGeometry(100, 100, 980, 780)
        self.setStyleSheet("background-color: #ffffff;")

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setStyleSheet("QScrollArea { border: none; }")
        self.setCentralWidget(scroll)
        container = QWidget(); scroll.setWidget(container)
        main = QVBoxLayout(container); main.setSpacing(18); main.setContentsMargins(24, 24, 24, 24)

        main.addWidget(self._create_top_bar())
        self.map = MapWidget(self); self.map.setMinimumHeight(320); main.addWidget(self.map)
        main.addWidget(self._create_welcome_and_weather())

        # Add schedule widget if user is a driver
        if backend_client.has_driver_profile(self.username):
            main.addWidget(self._create_schedule_widget())

        main.addWidget(self._create_main_actions())
        main.addWidget(self._create_secondary_actions())
        main.addStretch()

        self.map.set_student(*self.student_pos)
        self.refresh_weather()

    def _create_top_bar(self): # build logo and aubus title; uses resolve_logo_path and qpixmap to load an image into a format Qt can draw on widget
        top = QWidget(); v = QVBoxLayout(top); h = QHBoxLayout()
        h.addStretch(1)
        logo = QLabel()
        path = resolve_logo_path("aub_logo_2.png")
        if path:
            pm = QPixmap(path).scaledToHeight(160, Qt.SmoothTransformation)
            logo.setPixmap(pm)
        title = QLabel("AUBus"); title.setFont(QFont("Arial", 44, QFont.Bold)); title.setStyleSheet("color:#670f0f; padding-left: 16px;")
        h.addWidget(logo); h.addWidget(title); h.addStretch(1); v.addLayout(h)
        return top


    def _create_welcome_and_weather(self): # greeting + shows rating and weather row
        f = QFrame(); f.setStyleSheet("QFrame { border:2px solid #670f0f; border-radius:12px; padding:16px; }")
        v = QVBoxLayout(f)
        welcome = QLabel(f"Welcome back, {self.username}!"); welcome.setFont(QFont("Arial", 20, QFont.Bold))
        welcome.setAlignment(Qt.AlignCenter); welcome.setStyleSheet("color:#670f0f;"); v.addWidget(welcome)

        # Display user rating
        avg_rating, rating_count = backend_client.get_user_rating(self.username)
        if avg_rating is not None:
            rating_text = f"Your Rating: ⭐ {avg_rating}/5 ({rating_count} ratings)"
        else:
            rating_text = "Your Rating: ⭐ No ratings yet"
        self.rating_label = QLabel(rating_text)
        self.rating_label.setAlignment(Qt.AlignCenter)
        self.rating_label.setFont(QFont("Arial", 12))
        self.rating_label.setStyleSheet("color: #D4AF77; font-weight: bold; margin: 5px 0;")
        v.addWidget(self.rating_label)

        row = QHBoxLayout()
        row.addWidget(QLabel("Weather city:"))
        self.city_combo = QLineEdit(); self.city_combo.setText("Beirut"); self.city_combo.setPlaceholderText("e.g., Beirut, Tripoli, Saida"); row.addWidget(self.city_combo)
        self.weather_lbl = QLabel("—"); row.addWidget(self.weather_lbl)
        btn = QPushButton("Refresh Weather"); btn.clicked.connect(self.refresh_weather); row.addWidget(btn)
        row.addStretch(1); v.addLayout(row)
        return f



    def refresh_rating(self):
        """Refresh the user's rating display."""
        # repull passenegr's rating from backend and update the label ; this is also used after backend updates
        print(f"[DEBUG] Refreshing rating for {self.username}")
        avg_rating, rating_count = backend_client.get_user_rating(self.username)
        print(f"[DEBUG] Got rating: avg={avg_rating}, count={rating_count}")

        if avg_rating is not None:
            rating_text = f"Your Rating: ⭐ {avg_rating:.1f}/5 ({rating_count} ratings)"
        else:
            rating_text = "Your Rating: ⭐ No ratings yet"

        if hasattr(self, 'rating_label'):
            self.rating_label.setText(rating_text)
            print(f"[DEBUG] Updated rating label to: {rating_text}")
        else:
            print("[DEBUG] rating_label not found!")





    def refresh_weather(self): # update weather text and move map marker to that city
        city = self.city_combo.text().strip() # get city from input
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

        self.student_pos = coords
        self.map.set_student(*self.student_pos)

    def _create_schedule_widget(self):
        """Display driver's regular commuting schedule (shown on passenger page if they're also a driver)."""
        f = QFrame()
        f.setStyleSheet("QFrame { background:#f0f8ff; border:2px solid #670f0f; border-radius:12px; padding:16px; }")
        v = QVBoxLayout(f)

        title = QLabel("📅 Your Commuting Schedule (Driver Mode)")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color:#670f0f;")
        v.addWidget(title)

        # Get driver profile from backend, call backend_client.get_driver_profile(username)
        try:
            profile = backend_client.get_driver_profile(self.username)
        except Exception as e:
            print(f"Error fetching driver profile: {e}")
            profile = {"has_profile": False}

        if profile.get("has_profile"): #if profile exists show area and loop over weekdays +show timings
            area = profile.get("area", "N/A")
            schedule = profile.get("schedule", {})

            # Display area
            area_label = QLabel("Pickup Area:")
            area_label.setStyleSheet("color:#666; font-size:12pt;")
            area_value = QLabel(f"📍 {area}")
            area_value.setFont(QFont("Arial", 16, QFont.Bold))
            area_value.setStyleSheet("color:#670f0f;")
            v.addWidget(area_label)
            v.addWidget(area_value)
            v.addSpacing(10)

            # Display weekly schedule
            schedule_label = QLabel("Weekly Schedule:")
            schedule_label.setStyleSheet("color:#666; font-size:12pt;")
            v.addWidget(schedule_label)

            # Create schedule grid
            days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            for day in days:
                time_str = schedule.get(day, "off")
                if time_str and time_str != "off":
                    day_text = f"📅 {day}: <b>{time_str}</b>"
                    style = "color:#670f0f; font-size:11pt;"
                else:
                    day_text = f"📅 {day}: <i>Off</i>"
                    style = "color:#999; font-size:11pt;"

                day_label = QLabel(day_text)
                day_label.setStyleSheet(style)
                v.addWidget(day_label)

            v.addSpacing(10)

            # Add note about availability
            note_label = QLabel("🔄 Available for rides within ±15 minutes of scheduled time")
            note_label.setStyleSheet("color:#888; font-size:10pt; margin-top:8px;")
            note_label.setAlignment(Qt.AlignCenter)
            v.addWidget(note_label)
        else:

            # show no schedule set if profile doesnt exist
            no_schedule = QLabel("No schedule set. Switch to Driver mode to set up your commuting schedule.")
            no_schedule.setStyleSheet("color:#888; font-style:italic;")
            no_schedule.setAlignment(Qt.AlignCenter)
            v.addWidget(no_schedule)

        return f

    def _create_main_actions(self): #main buttons for ride flow and connects them to appropriate methods
        # request ride button connected to _open_request_dialog
        # chat --> _open_chat ( which is disabled at first)...
        f = QFrame(); f.setStyleSheet("QFrame { background:#fef7f7; border:2px solid #670f0f; border-radius:12px; padding:20px; }")
        v = QVBoxLayout(f)
        t = QLabel("How can we help you today?"); t.setFont(QFont("Arial", 14, QFont.Bold)); t.setStyleSheet("color:#670f0f;"); v.addWidget(t)
        row = QHBoxLayout()
        self.request_btn = QPushButton("Request a Ride 🚗"); self.request_btn.setMinimumHeight(60)
        self.request_btn.setStyleSheet("QPushButton { background:#670f0f; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.request_btn.clicked.connect(self._open_request_dialog); row.addWidget(self.request_btn)

        self.chat_btn = QPushButton("Chat with Driver 💬"); self.chat_btn.setMinimumHeight(60); self.chat_btn.setEnabled(False)
        self.chat_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.chat_btn.clicked.connect(self._open_chat)
        row.addWidget(self.chat_btn)
        self.end_btn = QPushButton("End Ride"); self.end_btn.setMinimumHeight(60); self.end_btn.setEnabled(False)
        self.end_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.end_btn.clicked.connect(self._end_ride)
        row.addWidget(self.end_btn)
        self.rate_btn = QPushButton("Rate Ride ⭐"); self.rate_btn.setMinimumHeight(60); self.rate_btn.setEnabled(False)
        self.rate_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.rate_btn.clicked.connect(self._rate_ride)
        row.addWidget(self.rate_btn)
        self.cancel_btn = QPushButton("Cancel Ride ❌"); self.cancel_btn.setMinimumHeight(60); self.cancel_btn.setEnabled(False)
        self.cancel_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.cancel_btn.clicked.connect(self._cancel_ride)
        row.addWidget(self.cancel_btn)
        v.addLayout(row)
        self.status_label = QLabel("No active ride request"); self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color:#999; margin-top:10px;"); v.addWidget(self.status_label)
        return f

    def _open_request_dialog(self): # opens the ride request pop up
        dlg = RequestRideDialog(self.username, self)
        dlg.ride_requested.connect(self._handle_ride_requested) # when dialog emits payload --> submit clicked--> handler function called
        dlg.exec_()

    def _handle_ride_requested(self, payload): # send actual request to backend and update the UI
        """Send ride request to backend with enhanced fields (direction, day, driver selection)."""
        city = payload['city']
        pickup = payload['pickup_details']
        dest = payload['destination']
        time_str = payload['time']
        karaoke = payload['karaoke']
        direction = payload.get('direction', 'to_aub')  # New field
        day = payload.get('day', 'Monday')  # New field
        driver = payload.get('driver')  # New field: manual driver selection

        # Determine area for matching based on direction, determines which area backend should match drivers on
        # For to_aub: match on pickup area (where passenger is picked up)
        # For from_aub: match on destination (where passenger is going home)
        if direction == "to_aub":
            area = pickup.strip() if pickup.strip() else city
        else:  # from_aub
            area = dest.strip() if dest.strip() else city

        # call backend and Send request to backend with new fields; backend will then send a request_ride JSON to server
        success, response, request_id = backend_client.request_ride(
            self.username,
            area,
            time_str,
            city=city,
            pickup=pickup,
            dest=dest,
            karaoke=karaoke,
            direction=direction,
            day=day,
            driver=driver
        )

        if success: #update the status label, enable chat and cancel buttons, store _current_request_id, show route on map 
            self.status_label.setText(f"✅ Ride #{request_id} requested from {pickup} at {time_str}")
            self.status_label.setStyleSheet("color:#670f0f; font-weight:bold;")

            # Enable chat and cancel buttons
            self.chat_btn.setEnabled(True)
            self.chat_btn.setStyleSheet("QPushButton { background:#670f0f; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
            self.cancel_btn.setEnabled(True)
            self.cancel_btn.setStyleSheet("QPushButton { background:#dc3545; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

            # Store the request_id for later use
            self.current_request_id = request_id

            # Display route on map - use actual pickup and dest, geocode if needed
            pickup_coords = LOCATION_COORDS.get(pickup)
            if not pickup_coords:
                # Try geocoding the pickup location
                pickup_coords = self.weather._geocode_city(pickup)

            dest_coords = LOCATION_COORDS.get(dest)
            if not dest_coords:
                # Try geocoding the destination
                dest_coords = self.weather._geocode_city(dest)

            if pickup_coords and dest_coords:
                start_lat, start_lon = pickup_coords
                end_lat, end_lon = dest_coords
                self.map.show_route(start_lat, start_lon, end_lat, end_lon)
            else:
                print(f"DEBUG: Could not geocode route: pickup={pickup}, dest={dest}")

            # if response includes matched drivers, show popup
            if "Matched drivers:" in response:
                QMessageBox.information(self, "Request Sent", response)
        else:
            QMessageBox.warning(self, "Error", f"Failed to request ride:\n{response}")

    def _create_secondary_actions(self):
        # help dialog, history dialog and driver account set up


        frame = QFrame()
        frame.setStyleSheet("QFrame { background-color: white; border: 2px solid #670f0f; border-radius: 15px; padding: 20px; }")
        v = QVBoxLayout(frame)
        t = QLabel("Shortcuts"); t.setFont(QFont("Arial", 14, QFont.Bold)); t.setStyleSheet("color:#670f0f;"); v.addWidget(t)
        shortcuts = QHBoxLayout()
        for text, func in [
            ("Help", self.show_help),
            ("History", self.show_history),
            ("Driver Account Setup", self._driver_setup_open),
        ]:
            btn = QPushButton(text)
            btn.setStyleSheet(
                "QPushButton { background-color: #670f0f; color: white; border-radius: 8px; padding: 10px 20px; font-size: 11pt; font-weight: bold; }"
                "QPushButton:hover { background-color: #8a1414; }"
            )
            btn.clicked.connect(func)
            shortcuts.addWidget(btn)
        shortcuts.addStretch(1); v.addLayout(shortcuts); return frame

    def _driver_setup_open(self): # called when driver account setup button clicked
        # Check if driver profile already exists
        # connects to backend_client--> to see if user has a drievr profile
        #connects to driver window and driverdetupdialog  ( for login or signing up as driver)
        if backend_client.has_driver_profile(self.username):
            # Profile exists, go directly to driver mode and close passenger window
            self.close()
            drv = Driver(self.username, self.password) if self.password else Driver(self.username)
            drv.show(); drv.raise_(); drv.activateWindow()
            self._driver_window = drv
        else:
            # No profile, show setup dialog, if accepted then close passenger window and open driver window
            dlg = DriverSetupDialog(self.username, self)
            if dlg.exec_() == QDialog.Accepted:
                self.close()
                drv = Driver(self.username, self.password) if self.password else Driver(self.username)
                drv.show(); drv.raise_(); drv.activateWindow()
                self._driver_window = drv

    def _open_chat(self):# self is the passenegr gui window/passenger page
        """Open P2P chat with driver."""

        #when user clicks chat button which is connected to _open_chat in create_main_actions()
        #drievr contact is set when driver accepts ride ; defined in _on_ride_accepted _notification
        if not self.driver_contact: # .driver-contact is suppsoed to hold driver's network address as a tuple with ip and port number; if it's none --> no driver has accepted yet
            # not--> nobody to chat with
            QMessageBox.warning(self, "No Driver", "No driver assigned yet. Wait for a driver to accept your request.")
            return #warning--> pops up on page saying no driver has been assigned yet
        # returns stops the function so passenger cant accidentally open chat before driver is assigned

        if self.chat_window and self.chat_window.isVisible(): # is chat window is already on screen/open and is already created then dont create another one
            self.chat_window.raise_() #bring chat window to front
            self.chat_window.activateWindow() # keyboard focus--> clicking chat again just focusus on same window and doesnt duplicate it
            return#stops here

    #extract host and port from driver_contact; specific network coordinates to connect to driver
        host, port = self.driver_contact #host=ip and prot =driver's chat server port
        self.chat_window = P2PChatWindow( #create chat window
            self.username, #pass passenger's username so chat knows who is sending
            role="passenger", #so chat window can label you as a passenger
            host=host,
            port=port,
            parent=None  # No parent to avoid thread issues
        )
        self.chat_window.show() #make new chat window visible

    def _cancel_ride(self):
        """Cancel the current ride request."""
        if not self.current_request_id: # make sure request exists
            QMessageBox.warning(self, "Error", "No active ride to cancel.")
            return

        # Confirm with user through the qmaessagebox
        reply = QMessageBox.question(
            self,
            "Cancel Ride",
            f"Are you sure you want to cancel ride #{self.current_request_id}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # Send CANCEL_RIDE command
        #call backend_client.cancelride(username, request id, reason)
        success, message = backend_client.cancel_ride(self.username, self.current_request_id, "Canceled by passenger")

        if success: #reset ride satte, disable button, update status
            QMessageBox.information(
                self,
                "Ride Canceled",
                f"Ride #{self.current_request_id} has been canceled."
            )

            # Reset state
            self.current_request_id = None

            # Update UI
            self.status_label.setText("No active ride request")
            self.status_label.setStyleSheet("color:#999; margin-top:10px;")

            self.chat_btn.setEnabled(False)
            self.chat_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
            self.cancel_btn.setEnabled(False)
            self.cancel_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
            self.request_btn.setEnabled(True)
        else:
            QMessageBox.warning(self, "Error", f"Failed to cancel ride:\n{message}")

    def _end_ride(self):
        #passenger tries to end ride--> passenger cant end ride on server so fct shows ask drievr to end
        """End the current ride (passenger can also end the ride)."""
        if not self.current_request_id: #checks request_id and assigned driver exists
            QMessageBox.warning(self, "Error", "No active ride to end.")
            return

        # Confirm with passenger
        reply = QMessageBox.question(
            self,
            "End Ride",
            f"Mark ride #{self.current_request_id} as completed?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # Send END_RIDE command (passenger ending, so driver must be notified)
        # Note: This requires the driver's username, which we stored as assigned_driver
        if not self.assigned_driver:
            QMessageBox.warning(self, "Error", "Driver information not available.")
            return

        # Passengers can't technically end rides - only drivers can via END_RIDE command
        # But passenger can mark as completed in their UI
        QMessageBox.information(
            self,
            "Ride Status",
            "You can ask your driver to end the ride, or wait for completion notification.\n\n"
            "For now, you can close the chat and wait for the driver to complete the ride."
        )

    def _rate_ride(self):
        #connects to ratingdialog and backend inside that dialog
        """Open rating dialog to rate the completed ride."""
        if not self.current_request_id: #check reqeust id and assigned driver exist
            QMessageBox.warning(self, "Error", "No ride to rate. Complete a ride first.")
            return

        if not self.assigned_driver:
            QMessageBox.warning(self, "Error", "Driver information not available.")
            return

        # Import rating dialog
        from rating_dialog import RatingDialog

        # Open rating dialog
        dialog = RatingDialog(
            self.username,
            self.current_request_id,
            self.assigned_driver,
            "driver",  # Rating a driver
            parent=self
        )
        #if rating accepted, thank user, reset state  disable rate button, update status and refresh passenger rating after delay
        if dialog.exec_() == QDialog.Accepted:
            QMessageBox.information(
                self,
                "Thank You!",
                "Thank you for rating your ride! Your feedback helps improve the service."
            )

            # After rating, fully reset state
            self.current_request_id = None
            self.assigned_driver = None
            self.driver_contact = None

            # Disable rate button after rating
            self.rate_btn.setEnabled(False)
            self.rate_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")

            # Update status
            self.status_label.setText("Ready to request a ride")
            self.status_label.setStyleSheet("color:#999; margin-top:10px;")

            # Refresh rating in case driver rated us
            QTimer.singleShot(500, self.refresh_rating)

    def show_help(self): HelpWidget(self).exec_() #open help widget

    def show_history(self): #calls backend-client's gethistory of user x method
        """Display ride history in a scrollable dialog."""
        history = backend_client.get_history(self.username)

        if not history: #no history
            QMessageBox.information(self, "Ride History", "No ride history found.")
            return

        # Create custom dialog with scroll, for each ride, build a "card: with the request id, status, route, date, role, user, rating info"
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
            rating_info = ride.get('rating')  # Get rating from the ride data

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
                background-color: #540c0c;
            }
        """)
        layout.addWidget(close_btn)

        dialog.exec_()

    # ---------- Notification Handlers ----------

    # notififcation handlers : from server to passenegr ;
    #only called by notificationListener signals
    def _on_ride_accepted_notification(self, data): #updates passenger window when driver accepts ride request
        """Handle notification when driver accepts the ride."""
        print(f"DEBUG: Received ride acceptance notification: {data}")
        driver = data.get("driver", "Unknown")
        request_id = data.get("request", "?")
        contact = data.get("contact", "")
        driver_rating = data.get("driver_rating")
        driver_rating_count = data.get("driver_rating_count", 0)
        car_model = data.get("car_model")
        car_type = data.get("car_type")
        car_capacity = data.get("car_capacity")
        license_plate = data.get("license_plate")
        print(f"DEBUG: Car info - model: {car_model}, type: {car_type}, capacity: {car_capacity}, plate: {license_plate}")

        # Parse contact info
        if contact and ":" in contact:
            ip, port = contact.split(":")
            self.driver_contact = (ip, int(port))

        self.assigned_driver = driver
        self.current_request_id = int(request_id) if request_id.isdigit() else None

        # Create rating display
        rating_text = ""
        if driver_rating is not None and driver_rating_count > 0:
            stars = "⭐" * int(driver_rating)
            rating_text = f"\n\nDriver Rating: {stars} ({driver_rating:.2f}/5.0 from {driver_rating_count} ride{'s' if driver_rating_count != 1 else ''})"
        elif driver_rating_count == 0:
            rating_text = "\n\nDriver Rating: No ratings yet (New driver)"

        # Create car information display
        car_info_text = ""
        if car_model or car_type or car_capacity or license_plate:
            car_info_text = "\n\n🚗 Vehicle Information:"
            if car_model:
                car_info_text += f"\n   Car: {car_model}"
            if car_type:
                car_info_text += f" ({car_type})"
            if car_capacity:
                car_info_text += f"\n   Capacity: {car_capacity} passengers"
            if license_plate:
                car_info_text += f"\n   License Plate: {license_plate}"

        # Show notification with rating, car info, and option to cancel
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("Ride Accepted!")
        msg.setText(f"Driver {driver} has accepted your ride!{rating_text}{car_info_text}\n\nRequest ID: {request_id}")
        msg.setInformativeText("Do you want to proceed with this ride?")

        proceed_btn = msg.addButton("Proceed", QMessageBox.AcceptRole)
        cancel_btn_dialog = msg.addButton("Cancel Ride", QMessageBox.RejectRole)
        msg.setDefaultButton(proceed_btn)

        result = msg.exec_()

        # If user chose to cancel
        if msg.clickedButton() == cancel_btn_dialog:
            # Cancel the ride
            success = backend_client.cancel_ride(self.username, self.current_request_id, "Passenger canceled after seeing driver info")
            if success:
                self.status_label.setText("Ride canceled")
                self.status_label.setStyleSheet("color:#dc3545; font-weight:bold; margin-top:10px;")
                QMessageBox.information(self, "Canceled", f"You have canceled the ride with driver {driver}.")
            else:
                QMessageBox.warning(self, "Cancel Failed", "Could not cancel the ride. Please try again.")
            return

        # User chose to proceed - Update UI
        self.status_label.setText(f"Driver {driver} is on the way!")
        self.status_label.setStyleSheet("color:#28a745; font-weight:bold; margin-top:10px;")

        self.chat_btn.setEnabled(True)
        self.chat_btn.setStyleSheet("QPushButton { background:#007bff; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.end_btn.setEnabled(True)
        self.end_btn.setStyleSheet("QPushButton { background:#28a745; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.cancel_btn.setEnabled(True)

        # Auto-open chat with a delay to give driver's server time to start
        QTimer.singleShot(500, self._open_chat)  # 500ms delay
        self.cancel_btn.setStyleSheet("QPushButton { background:#dc3545; color:white; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.request_btn.setEnabled(False)



    def _on_ride_canceled_notification(self, data): # driver/server canceled ride
        """Handle notification when ride is canceled."""

        by_user = data.get("by", "Unknown")
        request_id = data.get("request", "?")

        QMessageBox.warning( #inform passenegr
            self,
            "Ride Canceled",
            f"Your ride #{request_id} was canceled by {by_user}."
        )

        # Reset ride state
        self.current_request_id = None
        self.assigned_driver = None
        self.driver_contact = None

        # Update UI, disable buttons 
        self.status_label.setText("Ready to request a ride")
        self.status_label.setStyleSheet("color:#999; margin-top:10px;")
        self.chat_btn.setEnabled(False)
        self.chat_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.end_btn.setEnabled(False)
        self.end_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.rate_btn.setEnabled(False)
        self.rate_btn.setStyleSheet("QPushButton { background:#ccc; color:#666; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.request_btn.setEnabled(True)

# close chat if opened
        if self.chat_window:
            self.chat_window.close()
            self.chat_window = None

    def _on_ride_completed_notification(self, data):
        """Handle notification when ride is completed."""
        driver = data.get("driver", "Unknown")
        request_id = data.get("request", "?")

        # Store for rating (keep request_id and driver)
        if request_id.isdigit():
            self.current_request_id = int(request_id)
        # assigned_driver already set, keep it for rating

        QMessageBox.information(
            self,
            "Ride Completed",
            f"Your ride with {driver} has been completed!\n\n"
            f"You can now rate your ride.\n\n"
            f"Thank you for using AUBus."
        )

        # Update UI - disable active ride buttons, enable rating
        self.status_label.setText(f"Ride completed - Rate your experience with {driver}!")
        self.status_label.setStyleSheet("color:#28a745; margin-top:10px;")
        self.chat_btn.setEnabled(False)
        self.end_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.rate_btn.setEnabled(True)
        self.rate_btn.setStyleSheet("QPushButton { background:#ffc107; color:#000; border-radius:12px; padding:14px; font-size:14pt; font-weight:bold; }")
        self.request_btn.setEnabled(True)

        # Close chat window
        if self.chat_window:
            self.chat_window.close()
            self.chat_window = None

    def _on_connection_lost(self):
        """Handle loss of notification connection."""
        print("[User] Notification connection lost")

    def closeEvent(self, event):
        #Qt calls this when window is closing
        """Stop listener when window closes."""
        if self.listener:
            self.listener.stop()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Arial", 10))
    win = User("john_doe")
    win.show()
    sys.exit(app.exec_())

