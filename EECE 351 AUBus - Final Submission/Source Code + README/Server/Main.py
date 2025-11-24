import socket # TCP/IP networking (sockets) – core for all client/server communication
import threading # To handle multiple TCP clients at the same time (one thread per connection)
import sys # For reading command-line arguments (port number)
import json # For encoding / decoding messages to/from JSON over TCP
import handlers # Business logic for each command (REGISTER, LOGIN, etc...)
import Database # Database initialization and access helpers

# This file implements a JSON-over-TCP server
# GUI Client (PyQt) creates a TCP socket and connects to (host, port)
# Why we used TCP:
# 1) Reliable stream: messages might arrive in chunks → we use a buffer
# 2) Duplex: server and client both send JSON over same TCP connection
# 3) Persistent: one TCP connection per client for all their actions

# Track currently logged-in users and their sockets (active TCP connections)
ONLINE = {}        # Maps username -> TCP socket (conn) used to send notifications
ONLINE_LOCK = threading.Lock() # Ensures thread-safe access to ONLINE across client threads

def send_json(conn, data):
    """
    Helper to send JSON response.
    conn: TCP socket returned by server.accept() or stored over a TCP connection
    data: dict that will be encoded as JSON and sent over the TCP stream
    """
    try:
        json_str = json.dumps(data) + "\n" # Serialize dict to JSON text and mark end-of-message with '\n'
        conn.send(json_str.encode("utf-8")) # Send JSON as bytes over the TCP connection to the client
        print(f"DEBUG [send_json]: Sent {len(json_str)} bytes") # Debug: how many bytes were written to the TCP stream
    except Exception as e:
        print(f"Error sending JSON: {e}") # Log basic error on TCP send failure
        import traceback
        traceback.print_exc() # Print full traceback for debugging

def handle_client(conn, addr):
    """Handle client connection with JSON protocol."""
    print(f"[NEW CONNECTION] {addr} connected.")

    # Send welcome message as JSON
    welcome = {
        "status": "connected",
        "message": "Connected to AUBus server",
        "protocol": "JSON", # We use line-delimited JSON messages over TCP
        "commands": ["REGISTER", "LOGIN", "DISCONNECT", "SET_PROFILE", "GO_ONLINE", "GO_OFFLINE",
                     "REQUEST_RIDE", "ACCEPT_RIDE", "END_RIDE", "CANCEL_RIDE", "HAS_PROFILE",
                     "SET_CONTACT", "LIST_REQUESTS", "LIST_ALL_DRIVERS", "GET_HISTORY", "RATE_RIDE", "GET_RATINGS"]
    }
    send_json(conn, welcome)  # Send welcome JSON over this TCP connection

    current_user = None  # Store username once LOGIN succeeds for this TCP connection
    buffer = "" # String buffer for partial data from TCP recv()

    # Main loop: keep reading from the TCP socket until disconnect or error

    while True:
        try:
             # Read up to 4096 bytes from TCP stream and decode to text
            data = conn.recv(4096).decode('utf-8')
            if not data: # If empty, the client closed the TCP connection
                break  # client disconnected

            buffer += data # Append incoming chunk to the buffer

            # Process complete JSON messages (lines ending with \n)
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1) # Split one full line, keep the rest in buffer
                line = line.strip() # Remove whitespace around the line
                if not line:  # Ignore empty lines
                    continue

                try:
                    request = json.loads(line) # Parse the JSON message received over TCP
                except json.JSONDecodeError as e:
                     # If JSON is invalid, notify client via same TCP connection
                    error_response = {"status": "error", "message": f"Invalid JSON: {str(e)}"}
                    send_json(conn, error_response)
                    continue

                # Normal commands flow: use 'command' key to know what client wants
                command = request.get("command", "").upper()
                response = {}  # Placeholder for handler's result

                print(f"DEBUG: Processing command: {command} from {addr}")

                # Handle commands. Each branch translates a JSON command -> handler call
                if command == "REGISTER":
                    # Create a new user account in the D
                    response = handlers.handle_register_json(request)

                elif command == "LOGIN":
                     # Verify username/password and log the user in
                    response = handlers.handle_login_json(request)
                    if response.get("status") == "success":
                        current_user = request.get("username")  # Link this TCP connection to this username
                        with ONLINE_LOCK:
                            ONLINE[current_user] = conn # Save TCP socket so we can later send push notifications

                elif command == "DISCONNECT":
                    # Client requests graceful disconnect over TCP
                    response = {"status": "success", "message": "Disconnected"}
                    send_json(conn, response) # Send final response before closing TCP connection
                    break # Exit loop → cleanup and close conn

                elif command == "HAS_PROFILE":
                    # Check if the user already has a profile
                    response = handlers.handle_has_profile_json(request)
                    print(f"DEBUG: HAS_PROFILE response: {response}")

                elif command == "SET_PROFILE":
                     # Create or update user profile (e.g., driver info, availability)
                    response = handlers.handle_set_profile_json(request)

                elif command == "GO_ONLINE":
                    # Mark driver as available for ride matching
                    response = handlers.handle_go_online_json(request)

                elif command == "GO_OFFLINE":
                     # Mark driver as unavailable
                    response = handlers.handle_go_offline_json(request)

                elif command == "SET_CONTACT":
                    # Store additional contact info (e.g., IP) for peer-to-peer uses
                    request["client_ip"] = addr[0]  # Add client IP
                    response = handlers.handle_set_contact_json(request)

                elif command == "REQUEST_RIDE":
                    # Passenger is requesting a ride
                    response = handlers.handle_request_ride_json(request)
                    # Send notifications to matched drivers
                    if response.get("status") == "success" and response.get("matched_drivers"):
                        matched = response["matched_drivers"] # List of usernames of matched drivers
                        req_id = response["request_id"]  # Ride request ID
                        notification = {  # Notification to be sent over TCP to drivers
                            "type": "NEW_REQUEST",
                            "request_id": req_id,
                            "from": request.get("username"),
                            "area": request.get("area"),
                            "time": request.get("time"),
                            "city": request.get("city", ""),
                            "pickup": request.get("pickup", ""),
                            "destination": request.get("destination", ""),
                            "karaoke": request.get("karaoke", False)
                        }
                        print(f"DEBUG: Matched drivers: {matched}, Online users: {list(ONLINE.keys())}")
                        # Use ONLINE dict to push this JSON over each matched driver's TCP connection
                        with ONLINE_LOCK:
                            for driver_name in matched:
                                if driver_name != request.get("username") and driver_name in ONLINE:
                                    try:
                                        print(f"DEBUG: Sending notification to {driver_name}")
                                        send_json(ONLINE[driver_name], notification)  # Uses driver's TCP socket
                                    except Exception as e:
                                        print(f"DEBUG: Failed to send to {driver_name}: {e}")
                                else:
                                    reason = "is requester" if driver_name == request.get("username") else "not in ONLINE"
                                    print(f"DEBUG: Skipping {driver_name} - {reason}")

                elif command == "ACCEPT_RIDE":
                    # Driver accepts a specific ride request
                    response = handlers.handle_accept_ride_json(request)
                    # Notify passenger, if online, over their stored TCP socket
                    if response.get("status") == "success" and response.get("passenger"):
                        passenger = response["passenger"]
                        with ONLINE_LOCK:
                            if passenger in ONLINE:
                                try:
                                    notification = {
                                        "type": "ACCEPTED",
                                        "driver": request.get("username"),
                                        "request_id": request.get("request_id"),
                                        "contact": response.get("contact", ""),
                                        "driver_rating": response.get("driver_rating"),
                                        "driver_rating_count": response.get("driver_rating_count", 0),
                                        "car_model": response.get("car_model"),
                                        "car_type": response.get("car_type"),
                                        "car_capacity": response.get("car_capacity"),
                                        "license_plate": response.get("license_plate")
                                    }
                                    print(f"DEBUG: Sending ACCEPTED notification to {passenger}: {notification}")
                                    send_json(ONLINE[passenger], notification)  # TCP push from server → passenger
                                except Exception:
                                    pass # Ignore send failures

                elif command == "CANCEL_RIDE":
                    # Cancel an existing ride (driver or passenger)
                    response = handlers.handle_cancel_ride_json(request)
                    # Notify the other party, if they are online
                    if response.get("status") == "success" and response.get("other_user"):
                        other_user = response["other_user"]
                        with ONLINE_LOCK:
                            if other_user in ONLINE:
                                try:
                                    notification = {
                                        "type": "CANCELED",
                                        "by": request.get("username"),
                                        "request_id": request.get("request_id")
                                    }
                                    send_json(ONLINE[other_user], notification) # TCP notification about cancellation
                                except Exception:
                                    pass

                elif command == "END_RIDE":
                    # Mark ride as completed
                    response = handlers.handle_end_ride_json(request)
                    # Notify passenger that the ride is complete
                    if response.get("status") == "success" and response.get("passenger"):
                        passenger = response["passenger"]
                        with ONLINE_LOCK:
                            if passenger in ONLINE:
                                try:
                                    notification = {
                                        "type": "COMPLETED",
                                        "driver": request.get("username"),
                                        "request_id": request.get("request_id")
                                    }
                                    send_json(ONLINE[passenger], notification) # TCP notification of completion
                                except Exception:
                                    pass

                elif command == "LIST_REQUESTS":
                    # Driver requests a list of open ride requests
                    print(f"DEBUG: Processing LIST_REQUESTS for {request.get('username')}")
                    response = handlers.handle_list_requests_json(request)
                    print(f"DEBUG: LIST_REQUESTS response: {response}")

                elif command == "LIST_ALL_DRIVERS":
                    # That function talks to the DB, gets all drivers with their ratings, and returns a JSON-style dict
                    response = handlers.handle_list_all_drivers_json(request)

                elif command == "GET_HISTORY":
                    # Fetch ride history for user
                    response = handlers.handle_get_history_json(request)

                elif command == "RATE_RIDE":
                    # Submit a rating for a completed ride
                    response = handlers.handle_rate_ride_json(request)

                elif command == "GET_RATINGS":
                    # Retrieve rating statistics for a user
                    response = handlers.handle_get_ratings_json(request)

                else:
                    # Any command that doesn't match the above
                    response = {"status": "error", "message": f"Unknown command: {command}"}

                # Send handler's response back over this TCP connection
                send_json(conn, response)

        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError) as e:
            # Client disconnected unexpectedly - this is normal, don't print full traceback
            print(f"[DISCONNECTED] {addr} closed connection: {type(e).__name__}")
            break
        except Exception as e:
            # Any other unexpected error while handling this TCP client
            print(f"[ERROR] {addr}: {e}")
            import traceback
            traceback.print_exc()
            break

    # Clean up on exit
    if current_user:
        with ONLINE_LOCK:
            # Remove this user from ONLINE only if this exact TCP socket is still mapped
            if ONLINE.get(current_user) is conn:
                ONLINE.pop(current_user, None)

    conn.close()  # Close the underlying TCP connection
    print(f"[DISCONNECTED] {addr} disconnected.") # Log final disconnection


def main():
    """
    Entry point for the AUBus TCP server.

    Responsibilities:
    - Read port from command-line arguments
    - Initialize the database
    - Create a TCP listening socket
    - Accept incoming TCP connections in a loop
    - For each connection, start a new thread that runs handle_client()
    """

    if len(sys.argv) != 2: # only want script name and port number
        print(f"Usage: python {sys.argv[0]} <port>")
        return

    # Initialize database BEFORE starting the server
    Database.initialize_database()

    # Read the port number from the command line
    port = int(sys.argv[1])

    # Use localhost for local testing
    host = "127.0.0.1"

    # Create a TCP socket
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Allow reusing the same address shortly after the server restarts
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # Attach the socket to (host, port) so clients can connect
    server.bind((host, port))

    # Start listening for clients
    server.listen()
    print(f"[STARTED] Server listening on {host}:{port} [JSON Protocol]")

    # Loop forever: accept new TCP clients and assign each one a thread
    while True:
        conn, addr = server.accept() # Block until a client connects; returns new TCP socket + client addr
        thread = threading.Thread(target=handle_client, args=(conn, addr)) # Function to handle all TCP traffic for this client
        thread.start() # Start the thread (now listening and processing that client's TCP stream)
        print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1}") # Number of client threads currently running

# Only run main() if this file is executed directly
if __name__ == "__main__":
    main()
