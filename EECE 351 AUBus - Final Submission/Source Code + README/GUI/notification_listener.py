# notification_listener.py
# Persistent connection listener for real-time push notifications

import socket
import threading # runin notification listener without freezing the gui
import json
from PyQt5.QtCore import QObject, pyqtSignal, Qt # qtObject is for signals and pyqtSignal is for event call back
# signal: an event happened; callback--> run this function nwhen that event happens

class NotificationListener(QObject): # inherits from qobject (parent class)
    """
    Maintains a persistent connection to the server to receive push notifications.
    --> so server can contact you anytime thus the socket created must be open the entire time so server can push notification whenever something happens and client is always listening
    Runs in a background thread.
    """

    # Signals for different notification types (all use AutoConnection which becomes QueuedConnection across threads)
    new_request_received = pyqtSignal(dict)  # {id, from, area, time}  signal emitted when a driver receives new ride request
    ride_accepted = pyqtSignal(dict)         # {driver, request, contact} when passenger is told that a driver accepted his request
    ride_canceled = pyqtSignal(dict)         # {by, request} when passenger or driver cancel ride
    ride_completed = pyqtSignal(dict)        # {driver, request} emitted when driver ends ride
    connection_lost = pyqtSignal() # if socket dies or login fails

    def __init__(self, username, password, host="127.0.0.1", port=5050, auto_reconnect=False):
        super().__init__() #initializing qobject so the signals work , calling constructor of the parent class qobject
        self.username = username
        self.password = password
        self.host = host # backend host, usually same machine
        self.port = port # backend port
        self.socket = None # will hold the tcp connection once connected
        self.running = False # controles the listening loop
        self.thread = None # reference to backgrounf thread
        self.auto_reconnect = auto_reconnect

    def start(self):
        """Start the listener in a background thread."""
        if self.running:
            return # already have a thread running so return to avoid multiple threads

        self.running = True
        self.thread = threading.Thread(target=self._listen, daemon=True) # create a daemon thread --> when gui app exits, thread wont keep code alive--> stops running
        self.thread.start()# runs _listen() in the background
        print(f"[NotificationListener] Started for user: {self.username}")

    def stop(self):
        """Stop the listener and close the connection."""
        self.running = False # exit _listen() loop because loop is basically infinity while app is open
        if self.socket:
            try:
                self.socket.close() # close tcp connection
            except:
                pass
        print(f"[NotificationListener] Stopped for user: {self.username}")

    def send_command(self, command_dict):
        """
        Send a JSON command through the persistent connection.

        Note: This sends the command but doesn't wait for response.
        The response will be received in the listening loop and processed.
        """
        if not self.socket or not self.running: # no socket or listener running then cant send
            print(f"[NotificationListener] Cannot send command - not connected")
            return None

        try:
            json_str = json.dumps(command_dict) + "\n"
            self.socket.sendall(json_str.encode("utf-8")) # sends all through the same socket ( using the connection already opened in listen method) unlike in backend client which opens a new socket 
            print(f"[NotificationListener] Sent command: {json_str.strip()}")
            return True
        except BrokenPipeError:
            print(f"[NotificationListener] Connection broken while sending")
            self.running = False
            return False
        except Exception as e:
            print(f"[NotificationListener] Error sending command: {e}")
            return False

    def _listen(self):
        """Background thread that maintains connection and listens for notifications. one tcp pipe is created and all bytes, even those from other methods will be sent through it"""
        try:
            # Connect to server
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM) # sokcet is created ONCE , here it's created inside listen ; it stays open the entire time listenerthe code is running
            self.socket.settimeout(None)  # Blocking mode for persistent connection; no time out so recv() waits forever until data arrives
            self.socket.connect((self.host, self.port)) # connect to backend main.oy

            # Read welcome banner (JSON); backend server sends a wecolme JSON messgae right after you connect to confirm connection success
            # so first thing in tcp stream is that welcome message that we dont read so need to take the first message sent by the server AFTER connection so it doesnt interfere with actual notifications
            try:
                welcome_data = self.socket.recv(4096).decode("utf-8", errors="ignore") # 4096--> takes in one single message and print it in terminal
                print(f"[NotificationListener] Welcome: {welcome_data.strip()}") # server sends a welcome banner right after you connect, you read it once and ignore the content
            except:
                pass

            # Login to establish session (JSON), login through the persistent socket so server whos who you are
            login_request = { #build a dictionnary ; command tells backend which handler to run
                "command": "LOGIN",
                "username": self.username, # which user owns this socket so backend knows where to send notifications
                "password": self.password
            }
            json_str = json.dumps(login_request) + "\n"
            self.socket.sendall(json_str.encode("utf-8")) # server receives line, sees login as command, runs login handler, and on succes stored this socket as your notification channel
            response_data = self.socket.recv(4096).decode("utf-8", errors="ignore").strip() # waits until some bytes arrive from server and decoded them  to json string

            try:
                response = json.loads(response_data) # parse json string into python dict; returns something like {"status":"success","message":"Logged in"}\n

                if response.get("status") != "success": # check status field, if login failed, stop the listener and tell gui invalid login
                    print(f"[NotificationListener] Login failed: {response.get('message')}")
                    self.connection_lost.emit() #  emit connection_lost signal to gui
                    return # stops _listen() completely
            except json.JSONDecodeError as e: # if parsing failed stop and notify gui
                print(f"[NotificationListener] Invalid login response: {e}")
                self.connection_lost.emit()
                return

            print(f"[NotificationListener] Connected and logged in as {self.username}")

            # Listen for notifications after login success--> MAIN LISTENING LOOP
            buffer = "" # accumulates incoming bytes because tcp might split json messages so buffer needed
            while self.running: # while program is alive
                try:
                    data = self.socket.recv(1024).decode("utf-8", errors="ignore") # wait for pushed data from backend
                    if not data: # if recv(1024) returns empty string then server closed the connection 
                        # Connection closed by server
                        print(f"[NotificationListener] Server closed connection (empty recv)")
                        break

                    buffer += data
                    print(f"[NotificationListener] Received {len(data)} bytes, buffer now {len(buffer)} bytes") # debugging info

                    # Process complete messages (lines ending with \n)
                    while "\n" in buffer: # each notification ends with a new line, while we have at least one completed message
                        line, buffer = buffer.split("\n", 1) # takes first full json message and buffer now has everything after it
                        line = line.strip()
                        if line:
                            self._process_notification(line) # if line isnt empty then send it to proces_notification which emits signals on gui side

                except socket.timeout:
                    continue
                except (ConnectionResetError, ConnectionAbortedError) as e:  #handling potential errors like socket disocnnection or death
                    print(f"[NotificationListener] Connection lost: {e}")
                    print(f"[NotificationListener] Buffer at time of disconnect: {repr(buffer)}")
                    # Process any remaining complete messages in buffer before breaking main loop
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        line = line.strip()
                        if line:
                            self._process_notification(line)
                    break
                except Exception as e:
                    print(f"[NotificationListener] Error receiving: {e}")
                    import traceback
                    traceback.print_exc()
                    break

        except Exception as e: # connect/login stage fails--> log error
            print(f"[NotificationListener] Connection error: {e}")
        finally: # what always runs once listen is ending--> only happens when _listen() stops ( if stop() called from gui, server closes your connection ( not data ) connection lost /error, login fails)
            if self.socket: # in the end, if socket runs, close it
                try:
                    self.socket.close()
                except:
                    pass
            self.connection_lost.emit() # so gui knows  listener is disconnected
            print(f"[NotificationListener] Connection closed for {self.username}")

    def _process_notification(self, message): # message = string coming from the socket
        # this function is called from _listen() every time you extract a full line
        """Parse and emit appropriate signal for each notification type."""
        print(f"[NotificationListener] Received: {message}")

        # Try to parse as JSON
        try:
            notif = json.loads(message)  # take json string from message and convert it to python dict
        except json.JSONDecodeError:
            # Not JSON, ignore (probably a response to a command)
            print(f"[NotificationListener] Ignoring non-JSON: {message}")
            return

        notif_type = notif.get("type") # reads type field --> type of message we're receiving
        # this is how you decide which gui event to trigger
        if notif_type == "NEW_REQUEST":
            # JSON format: {"type": "NEW_REQUEST", "request_id": 1, "from": "user", "area": "Hamra", ...}


            data = { # here takes backend info and format and converts it into a GUI friendly format
                "id": str(notif.get("request_id")), # getting request id from server
                "from": notif.get("from"), #get passenger username
                "area": notif.get("area"),
                "time": notif.get("time"),
                "city": notif.get("city", ""),
                "pickup": notif.get("pickup", ""),
                "destination": notif.get("destination", ""),
                "karaoke": notif.get("karaoke", False)
            }
            self.new_request_received.emit(data) # emits signal to gui and gives it the info

        elif notif_type == "ACCEPTED": # backend is telling passenger the ride was accepted
            # JSON format: {"type": "ACCEPTED", "driver": "...", "request_id": 1, "contact": "...", "driver_rating": ..., "driver_rating_count": ..., "car_model": ..., "car_type": ..., "car_capacity": ..., "license_plate": ...}
            data = {
                "driver": notif.get("driver"),
                "request": str(notif.get("request_id")),
                "contact": notif.get("contact", ""),
                "driver_rating": notif.get("driver_rating"),
                "driver_rating_count": notif.get("driver_rating_count", 0),
                "car_model": notif.get("car_model"),
                "car_type": notif.get("car_type"),
                "car_capacity": notif.get("car_capacity"),
                "license_plate": notif.get("license_plate")
            }
            self.ride_accepted.emit(data) # passenger gui listes to this and pops "driver accepted" and shows driver details on screen

        elif notif_type == "CANCELED":
            # JSON format: {"type": "CANCELED", "by": "...", "request_id": 1}
            data = {
                "by": notif.get("by"), # who canceled
                "request": str(notif.get("request_id"))
            }
            self.ride_canceled.emit(data) # gui gets event, removes ride form active lists and shows on screen ride canceled by x

        elif notif_type == "COMPLETED":
            # JSON format: {"type": "COMPLETED", "driver": "...", "request_id": 1}
            data = {
                "driver": notif.get("driver"),
                "request": str(notif.get("request_id"))
            }
            self.ride_completed.emit(data) # passenegr gui receives this pop up, moves ride to history and opens rating dialog

        else:
            # Unknown notification type or regular response
            print(f"[NotificationListener] Unknown notification type: {notif_type}")
