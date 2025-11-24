# backend_client.py
# Reusable functions for communicating with the backend server

import socket
import json

BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 5050


def send_json_command(command_dict: dict, timeout=10) -> dict:
    """
    Send a JSON command to the backend server and return the JSON response.

    Args:
        command_dict: Dictionary containing command and parameters
        timeout: Socket timeout in seconds

    Returns:
        Response dictionary from server, or error dict on failure
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect((BACKEND_HOST, BACKEND_PORT))

            # Receive and discard welcome message (should be JSON)
            try:
                welcome_buffer = ""
                s.settimeout(5)  # 5 seconds for welcome message
                while "\n" not in welcome_buffer:
                    chunk = s.recv(4096).decode("utf-8", errors="ignore")
                    if not chunk:
                        break
                    welcome_buffer += chunk
                welcome_data = welcome_buffer.split("\n", 1)[0] if "\n" in welcome_buffer else welcome_buffer
                print(f"DEBUG: Welcome message: {welcome_data.strip() if welcome_data else 'EMPTY'}")
                s.settimeout(timeout)  # Reset to original timeout
            except socket.timeout:
                print(f"DEBUG: Welcome timeout - continuing")
                s.settimeout(timeout)
            except Exception as e:
                print(f"DEBUG: Welcome message error: {e}")

            # Send JSON command
            json_str = json.dumps(command_dict) + "\n"
            s.sendall(json_str.encode("utf-8"))
            print(f"DEBUG: Sent: {json_str.strip()}")

            # Small delay to ensure server processes and responds
            import time
            time.sleep(0.05)

            # Receive JSON response (with buffering and retry logic)
            buffer = ""
            max_attempts = 5
            attempt = 0

            while "\n" not in buffer and attempt < max_attempts:
                try:
                    chunk = s.recv(4096).decode("utf-8", errors="ignore")
                    if not chunk:
                        # No data received, wait and retry
                        print(f"DEBUG: No data on attempt {attempt + 1}, retrying...")
                        attempt += 1
                        time.sleep(0.2)
                        continue
                    buffer += chunk
                    print(f"DEBUG: Received {len(chunk)} bytes")
                except socket.timeout:
                    print(f"DEBUG: Timeout on attempt {attempt + 1}")
                    attempt += 1
                    time.sleep(0.1)
                    continue

            # Extract first complete JSON message
            if "\n" in buffer:
                response_data = buffer.split("\n", 1)[0].strip()
            else:
                response_data = buffer.strip()

            print(f"DEBUG: Received: {response_data}")

            if not response_data:
                return {"status": "error", "message": "Empty response from server after multiple attempts"}

            response = json.loads(response_data)
            return response

    except ConnectionRefusedError:
        print(f"ERROR: Cannot connect to server at {BACKEND_HOST}:{BACKEND_PORT}. Is the server running?")
        return {"status": "error", "message": "Server not running. Please start the server first."}
    except socket.timeout:
        print(f"ERROR: Connection to server timed out.")
        return {"status": "error", "message": "Server connection timed out."}
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON response: {e}")
        print(f"ERROR: Raw data was: {repr(response_data)}")
        return {"status": "error", "message": f"Invalid JSON response: {str(e)}"}
    except Exception as e:
        print(f"Backend error: {e}")
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


def authenticate(username: str, password: str) -> bool:
    """Authenticate user with backend."""
    request = {
        "command": "LOGIN",
        "username": username,
        "password": password
    }
    response = send_json_command(request)
    return response.get("status") == "success"


def register_user(username: str, password: str, real_name: str, email: str) -> tuple:
    """
    Register a new user.

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "REGISTER",
        "username": username,
        "password": password,
        "real_name": real_name,  # No need to replace spaces in JSON
        "email": email
    }
    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def has_driver_profile(username: str) -> bool:
    """
    Check if user has a driver profile.

    Returns:
        True if driver profile exists, False otherwise
    """
    request = {
        "command": "HAS_PROFILE",
        "username": username
    }
    response = send_json_command(request)
    return response.get("has_profile", False)


def get_driver_profile(username: str) -> dict:
    """
    Get driver profile details.

    Returns:
        Dict with profile info: {"has_profile": bool, "area": str, "depart_time": str}
        or {"has_profile": False} if no profile
    """
    request = {
        "command": "HAS_PROFILE",
        "username": username
    }
    response = send_json_command(request)
    return response


def set_driver_profile(username: str, area: str, schedule: dict = None, depart_time: str = None) -> tuple:
    """
    Set driver profile with weekly schedule (Mon-Fri) or single time (backward compatible).

    Args:
        username: Driver username
        area: Pickup area
        schedule: Dict with weekday times, e.g. {"Monday": "08:00", "Tuesday": "off", ...}
        depart_time: Single time for all days (backward compatible, used if schedule is None)

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "SET_PROFILE",
        "username": username,
        "area": area
    }

    if schedule:
        # New format: weekly schedule
        request["schedule"] = schedule
    elif depart_time:
        # Old format: single time for all days
        request["time"] = depart_time
    else:
        return False, "Either schedule or depart_time must be provided"

    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def request_ride(username: str, area: str, time: str, **kwargs) -> tuple:
    """
    Request a ride with optional extras including direction, day, and manual driver selection.

    Args:
        username: Passenger username
        area: Pickup area
        time: Desired pickup time in HH:MM format
        **kwargs: Optional fields (city, pickup, dest, karaoke, direction, day, driver)

    Returns:
        (success: bool, response: str, request_id: int or None)
    """
    request = {
        "command": "REQUEST_RIDE",
        "username": username,
        "area": area,
        "time": time
    }

    # Add optional fields (no need to replace spaces in JSON)
    if "city" in kwargs:
        request["city"] = kwargs["city"]
    if "pickup" in kwargs:
        request["pickup"] = kwargs["pickup"]
    if "dest" in kwargs:
        request["destination"] = kwargs["dest"]
    if "karaoke" in kwargs:
        request["karaoke"] = bool(kwargs["karaoke"])
    if "direction" in kwargs:
        request["direction"] = kwargs["direction"]
    if "day" in kwargs:
        request["day"] = kwargs["day"]
    if "driver" in kwargs:
        request["driver"] = kwargs["driver"]

    response = send_json_command(request)

    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    request_id = response.get("request_id")

    return success, message, request_id


def accept_ride(driver_username: str, request_id: int) -> tuple:
    """
    Accept a ride request.

    Returns:
        (success: bool, message: str, passenger: str or None, contact: tuple or None)
    """
    request = {
        "command": "ACCEPT_RIDE",
        "username": driver_username,
        "request_id": request_id
    }
    response = send_json_command(request)

    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    passenger = response.get("passenger")

    # Parse contact info if available
    contact = None
    contact_str = response.get("contact", "")
    if contact_str and ":" in contact_str:
        try:
            ip, port = contact_str.split(":")
            contact = (ip, int(port))
        except Exception as e:
            print(f"Error parsing contact info: {e}")

    return success, message, passenger, contact


def cancel_ride(username: str, request_id: int, reason: str = "") -> tuple:
    """
    Cancel a ride request.

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "CANCEL_RIDE",
        "username": username,
        "request_id": request_id
    }
    if reason:
        request["reason"] = reason

    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def end_ride(driver_username: str, request_id: int) -> tuple:
    """
    End/complete a ride.

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "END_RIDE",
        "username": driver_username,
        "request_id": request_id
    }
    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def go_online(username: str) -> tuple:
    """
    Set driver status to online/available.

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "GO_ONLINE",
        "username": username
    }
    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def go_offline(username: str) -> tuple:
    """
    Set driver status to offline/unavailable.

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "GO_OFFLINE",
        "username": username
    }
    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def set_contact(username: str, port: int) -> tuple:
    """
    Set user's contact info for P2P chat.

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "SET_CONTACT",
        "username": username,
        "port": port
    }
    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def list_requests(username: str) -> list:
    """
    Get list of pending ride requests for a driver.

    Returns:
        List of request dictionaries
    """
    request = {
        "command": "LIST_REQUESTS",
        "username": username
    }
    response = send_json_command(request)
    if response.get("status") == "success":
        return response.get("requests", [])
    return []


def get_history(username: str) -> list:
    """
    Get ride history for a user.

    Returns:
        List of completed ride dictionaries
    """
    request = {
        "command": "GET_HISTORY",
        "username": username
    }
    response = send_json_command(request)
    if response.get("status") == "success":
        return response.get("history", [])
    return []


def rate_ride(username: str, request_id: int, rating: int, comment: str = "") -> tuple:
    """
    Rate a completed ride.

    Args:
        username: User submitting the rating
        request_id: Ride request ID
        rating: Rating value (1-5)
        comment: Optional comment

    Returns:
        (success: bool, message: str)
    """
    request = {
        "command": "RATE_RIDE",
        "username": username,
        "request_id": request_id,
        "rating": rating
    }
    if comment:
        request["comment"] = comment

    response = send_json_command(request)
    success = response.get("status") == "success"
    message = response.get("message", "Unknown error")
    return success, message


def get_ratings(username: str) -> dict:
    """
    Get rating statistics for a driver.

    Returns:
        Dictionary with rating info (average, count, etc.)
    """
    request = {
        "command": "GET_RATINGS",
        "username": username
    }
    response = send_json_command(request)
    if response.get("status") == "success":
        return {
            "average": response.get("average"),
            "count": response.get("count"),
            "ratings": response.get("ratings", [])
        }
    return {"average": None, "count": 0, "ratings": []}


def get_all_drivers() -> list:
    """
    Get list of all drivers with their ratings and schedules.

    Returns:
        List of driver dictionaries with info including area, schedule, rating
    """
    request = {
        "command": "LIST_ALL_DRIVERS"
    }
    response = send_json_command(request)
    if response.get("status") == "success":
        return response.get("drivers", [])
    return []


def get_user_rating(username: str) -> tuple:
    """
    Get average rating for a user (passenger or driver).

    Returns:
        (average_rating: float or None, rating_count: int)
    """
    ratings = get_ratings(username)
    return ratings.get("average"), ratings.get("count", 0)
