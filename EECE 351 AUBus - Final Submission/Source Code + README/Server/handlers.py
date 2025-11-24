# handlers.py
# Command handlers for the socket server (plain text protocol).
# Expects commands like:
#   REGISTER <username> <password>
#   LOGIN <username> <password>


from Database.users_dao import add_user, check_login, get_user_id, get_username_by_id
from Database.drivers_dao import set_driver_profile, find_matching_drivers, set_driver_contact, get_driver_contact, set_driver_available, get_driver_profile
from Database.requests_dao import create_request, get_request_by_id, accept_request, get_pending_requests_for_driver, get_ride_history
from Database.requests_dao import (
    create_request,
    get_request_details,
    set_status_canceled,
    set_status_completed,
)
from Database.drivers_dao import set_driver_available  # ensure this exists
from Database.ratings_dao import add_rating, get_average_rating, get_user_ratings, has_rated, get_rating_for_request


def parse_hhmm_to_minutes(hhmm):
    # "07:45" -> 7*60 + 45 = 465
    parts = hhmm.split(":")
    if len(parts) != 2:
        return None
    try:
        h = int(parts[0]); m = int(parts[1])
        if not (0 <= h <= 23 and 0 <= m <= 59):
            return None
        return h*60 + m
    except:
        return None


def handle_register(parts):
    """
    Expected: parts = ["REGISTER", "<username>", "<password>", "<real_name>", "<email>"]
    Returns a short status message string.
    """
    print(f"DEBUG handle_register: received {len(parts)} parts: {parts}")
    if len(parts) != 5:
        return f"Usage: REGISTER <username> <password> <real_name> <email> (received {len(parts)} parts)"

    username, password, real_name, email = parts[1], parts[2], parts[3], parts[4]

    # Basic sanity checks
    if " " in username or " " in password:
        return "Username and password must not contain spaces."

    ok = add_user(username, password, real_name, email)
    if ok:
        return f"Registration successful. Welcome!"
    else:
        return "Username already exists or invalid."


def handle_login(parts):
    """
    Expected: parts = ["LOGIN", "<username>", "<password>"]
    Returns a short status message string.
    """
    if len(parts) != 3:
        return "Usage: LOGIN <username> <password>"

    username, password = parts[1], parts[2]
    ok = check_login(username, password)

    if ok:
        # fetch user id
        uid = get_user_id(username)
        return f"Login successful. user_id={uid}"
    else:
        return "Invalid username or password."

def handle_has_profile(parts):
    """
    Check if user has a driver profile.
    Usage: HAS_PROFILE <username>
    """
    if len(parts) != 2:
        return "Usage: HAS_PROFILE <username>"
    username = parts[1]
    uid = get_user_id(username)
    if not uid:
        return "no"

    profile = get_driver_profile(uid)
    if profile:
        return "yes"
    else:
        return "no"


def handle_set_profile(parts):
    """
    Driver sets their area + weekly schedule (Mon-Fri).
    Usage: SET_PROFILE <username> <area> <mon_time> <tue_time> <wed_time> <thu_time> <fri_time>
    Time format: HH:MM or "off" to disable a day
    Example: SET_PROFILE ali Hamra 07:45 07:45 off 08:00 07:30
    """
    if len(parts) != 8:
        return "Usage: SET_PROFILE <username> <area> <mon_time> <tue_time> <wed_time> <thu_time> <fri_time> (use 'off' to disable a day)"

    username, area = parts[1], parts[2]
    mon_str, tue_str, wed_str, thu_str, fri_str = parts[3], parts[4], parts[5], parts[6], parts[7]

    uid = get_user_id(username)
    if not uid:
        return "Unknown user. Please REGISTER/LOGIN first."

    # Parse each day's time (or None if "off") minutes after midnight
    def parse_time(time_str):
        if time_str.lower() in ("off", "none", "-"): #to ignore any variations with uppercase 
            return None #day off
        minutes = parse_hhmm_to_minutes(time_str)
        if minutes is None:
            raise ValueError(f"Invalid time format: {time_str}")
        return minutes

    try:
        mon_depart = parse_time(mon_str)
        tue_depart = parse_time(tue_str)
        wed_depart = parse_time(wed_str)
        thu_depart = parse_time(thu_str)
        fri_depart = parse_time(fri_str)
    except ValueError as e:
        return f"Error: {e}. Use HH:MM (24h) or 'off' for each day."

    set_driver_profile(uid, area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart)

    schedule_str = f"Mon:{mon_str} Tue:{tue_str} Wed:{wed_str} Thu:{thu_str} Fri:{fri_str}"
    return f"Profile saved for {username}: area={area}, schedule=[{schedule_str}]"

def handle_go_online(parts):
    """
    Set driver as available to receive ride requests.
    Usage: GO_ONLINE <username>
    """
    if len(parts) != 2:
        return "Usage: GO_ONLINE <username>"
    username = parts[1]
    uid = get_user_id(username)
    if not uid:
        return "Unknown user. Please LOGIN first."

    # Check if driver has a profile
    profile = get_driver_profile(uid)
    if not profile:
        return "No driver profile found. Please set your profile first with SET_PROFILE."

    set_driver_available(uid, 1)
    return f"Driver {username} is now ONLINE and available for ride requests."

def handle_go_offline(parts):
    """
    Set driver as unavailable (won't receive ride requests).
    Usage: GO_OFFLINE <username>
    """
    if len(parts) != 2:
        return "Usage: GO_OFFLINE <username>"
    username = parts[1]
    uid = get_user_id(username)
    if not uid:
        return "Unknown user. Please LOGIN first."

    set_driver_available(uid, 0)
    return f"Driver {username} is now OFFLINE."

def handle_set_contact(parts, client_ip):
    """
    Driver publishes a listener port so passengers can connect P2P.
    Usage: SET_CONTACT <username> <port>
    """
    if len(parts) != 3:
        return "Usage: SET_CONTACT <username> <port>"
    username, port_s = parts[1], parts[2]
    uid = get_user_id(username)
    if not uid:
        return "Unknown user. Please LOGIN first."
    try:
        port = int(port_s)
        if not (1 <= port <= 65535):
            return "Invalid port."
    except:
        return "Invalid port."
    # Save the IP as seen by the server, plus the provided port
    set_driver_contact(uid, client_ip, port)
    return f"Contact saved for {username}: {client_ip}:{port}"

def handle_request_ride(parts):
    """
    Passenger requests a ride with enhanced options.

    Usage (backward compatible):
      REQUEST_RIDE <username> <area> <HH:MM>
    Optional GUI extras (key=value; spaces use underscores):
      [city=<city>] [pickup=<pickup_details>] [dest=<destination>] [karaoke=0|1]
      [direction=to_aub|from_aub] [day=Monday|Tuesday|etc] [driver=<driver_username>]

    Returns: (message_str, [matched_driver_usernames], request_id)
    """
    if len(parts) < 4:
        return ("Usage: REQUEST_RIDE <username> <area> <HH:MM> [city=...] [pickup=...] [dest=...] [karaoke=0|1] [direction=...] [day=...] [driver=...]", [])

    username, area, hhmm = parts[1], parts[2], parts[3]
    uid = get_user_id(username)
    if not uid:
        return ("Unknown user. Please REGISTER/LOGIN first.", [])

    minutes = parse_hhmm_to_minutes(hhmm)
    if minutes is None:
        return ("Invalid time. Use HH:MM (24h).", [])

    # ---- Parse optional key=value pairs from parts[4:] ----
    kv = {}
    for tok in parts[4:]:
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip().lower()] = v.strip()

    # Allow underscores instead of spaces (plain-text protocol friendly)
    def _val(name, default=""):
        return kv.get(name, default).replace("_", " ").strip()

    city    = _val("city", "")
    pickup  = _val("pickup", "")
    dest    = _val("dest", _val("destination", ""))
    karaoke = kv.get("karaoke", "0").lower() in ("1", "true", "yes", "y")
    direction = kv.get("direction", "to_aub").lower()
    day_of_week = kv.get("day", "Monday")  # Default to Monday if not specified
    driver_username = kv.get("driver", "").strip()

    # Validate direction
    if direction not in ("to_aub", "from_aub"):
        return (f"Invalid direction: {direction}. Use 'to_aub' or 'from_aub'.", [])

    # Get requested driver ID if specified
    requested_driver_id = None
    if driver_username:
        requested_driver_id = get_user_id(driver_username)
        if not requested_driver_id:
            return (f"Unknown driver: {driver_username}", [])

    # ---- Create request ----
    req_id = create_request(
        user_id=uid,
        area=area,
        desired_minutes=minutes,
        status="pending",
        city=city,
        pickup_details=pickup,
        destination=dest,
        karaoke=int(karaoke),
        direction=direction,
        day_of_week=day_of_week,
        requested_driver_id=requested_driver_id
    )

    # ---- Find drivers to notify ----
    if requested_driver_id:
        # Manual selection: only notify the requested driver
        driver_ids = [requested_driver_id]
        print(f"DEBUG REQUEST_RIDE: Manual selection, driver_id={requested_driver_id}")
    else:
        # Automatic matching: find drivers by area, day, time, and direction
        driver_ids = find_matching_drivers(area, minutes, day_of_week, direction=direction, window=15)
        print(f"DEBUG REQUEST_RIDE: area={area}, day={day_of_week}, direction={direction}, minutes={minutes}, found {len(driver_ids)} matching drivers")
        driver_ids = [did for did in driver_ids if did != uid]  # don't match requester

    driver_usernames, contact_lines = [], []
    for did in driver_ids:
        uname = get_username_by_id(did)
        if not uname:
            continue
        driver_usernames.append(uname)

        contact = get_driver_contact(did)
        if contact:
            ip, port = contact
            if ip and port:
                contact_lines.append(f"CONTACT {uname} {ip} {port}")

    # ---- Build response text ----
    extra_bits = []
    if city:   extra_bits.append(f"city={city}")
    if pickup: extra_bits.append(f"pickup={pickup}")
    if dest:   extra_bits.append(f"dest={dest}")
    if karaoke: extra_bits.append("karaoke=1")
    if direction: extra_bits.append(f"direction={direction}")
    if day_of_week: extra_bits.append(f"day={day_of_week}")
    if driver_username: extra_bits.append(f"driver={driver_username}")

    meta = (" [" + ", ".join(extra_bits) + "]") if extra_bits else ""
    msg = f"Request {req_id} recorded{meta}. Matched drivers: {', '.join(driver_usernames) if driver_usernames else 'none'}"
    if contact_lines:
        msg += "\n" + "\n".join(contact_lines)

    return (msg, driver_usernames, req_id)


def handle_accept_ride(parts):
    """
    Driver accepts a ride request.
    Usage: ACCEPT_RIDE <driver_username> <request_id>
    Returns: (response_text, passenger_username_or_None)
    """
    if len(parts) != 3:
        return ("Usage: ACCEPT_RIDE <driver_username> <request_id>", None)

    driver_username, req_id_s = parts[1], parts[2]

    # Resolve driver
    driver_id = get_user_id(driver_username)
    if not driver_id:
        return ("Unknown driver. Please LOGIN first.", None)

    # Parse request id
    try:
        request_id = int(req_id_s)
    except:
        return ("Invalid request id.", None)

    # Fetch request row
    row = get_request_by_id(request_id)
    if not row:
        return ("Request not found.", None)

    # row is a 10-field tuple: (request_id, user_id, status, assigned_driver_id, area, desired_minutes, city, pickup_details, destination, karaoke)
    passenger_id = row[1]
    status = row[2]
    assigned_driver_id = row[3]

    if status != "pending":
        return (f"Request {request_id} is not pending (status={status}).", None)

    # Try to accept
    ok = accept_request(request_id, driver_id)
    if not ok:
        # Someone else accepted first
        return (f"Request {request_id} was already accepted.", None)

    # Mark driver unavailable
    set_driver_available(driver_id, 0)

    # For notify
    passenger_username = get_username_by_id(passenger_id)

    # Get driver contact info for P2P chat
    contact = get_driver_contact(driver_id)
    if contact:
        ip, port = contact
        return (f"Accepted request {request_id}. Passenger={passenger_username} Contact={ip}:{port}", passenger_username)
    else:
        return (f"Accepted request {request_id}. Passenger={passenger_username}", passenger_username)

def handle_cancel_ride(parts):
    """
    Cancel a ride (by passenger or by assigned driver).
    Usage: CANCEL_RIDE <username> <request_id> [reason...]
    Returns: (message, other_party_username_or_None)
    """
    if len(parts) < 3:
        return ("Usage: CANCEL_RIDE <username> <request_id> [reason]", None)

    username, req_id_s = parts[1], parts[2]
    uid = get_user_id(username)
    if not uid:
        return ("Unknown user. Please LOGIN first.", None)

    try:
        request_id = int(req_id_s)
    except:
        return ("Invalid request id.", None)

    row = get_request_details(request_id)
    if not row:
        return ("Request not found.", None)

    passenger_id = row['user_id']
    status = row['status']
    assigned_driver_id = row['assigned_driver_id']

    # Authorization: passenger can cancel their request; assigned driver can cancel too
    is_passenger = (uid == passenger_id)
    is_assigned_driver = (assigned_driver_id is not None and uid == assigned_driver_id)

    if not (is_passenger or is_assigned_driver):
        return ("Not allowed to cancel this request.", None)

    # Perform cancellation
    ok = set_status_canceled(request_id)
    if not ok:
        return (f"Request {request_id} cannot be canceled (status={status}).", None)

    # If a driver was assigned, make them available again
    other_username = None
    if assigned_driver_id:
        set_driver_available(assigned_driver_id, 1)
        # notify the other party
        other_username = get_username_by_id(passenger_id) if is_assigned_driver else get_username_by_id(assigned_driver_id)

    return (f"Request {request_id} canceled.", other_username)


def handle_end_ride(parts):
    """
    End (complete) an in-progress ride. Only the assigned driver can end it.
    Usage: END_RIDE <driver_username> <request_id>
    Returns: (message, passenger_username_or_None)
    """
    if len(parts) != 3:
        return ("Usage: END_RIDE <driver_username> <request_id>", None)

    driver_username, req_id_s = parts[1], parts[2]
    driver_id = get_user_id(driver_username)
    if not driver_id:
        return ("Unknown driver. Please LOGIN first.", None)

    try:
        request_id = int(req_id_s)
    except:
        return ("Invalid request id.", None)

    row = get_request_details(request_id)
    if not row:
        return ("Request not found.", None)

    passenger_id = row['user_id']
    status = row['status']
    assigned_driver_id = row['assigned_driver_id']

    if assigned_driver_id != driver_id:
        return ("You are not the assigned driver for this request.", None)
    if status != "in_progress":
        return (f"Request {request_id} is not in progress (status={status}).", None)

    ok = set_status_completed(request_id, driver_id)
    if not ok:
        return (f"Request {request_id} could not be completed.", None)

    # Free the driver
    set_driver_available(driver_id, 1)

    passenger_username = get_username_by_id(passenger_id)
    return (f"Request {request_id} completed.", passenger_username)


def handle_list_requests(parts):
    """
    List pending ride requests matching the driver's profile.
    Now includes passenger rating in the response.
    Usage: LIST_REQUESTS <driver_username>
    Returns: Formatted list of pending requests with passenger ratings
    """
    if len(parts) != 2:
        return "Usage: LIST_REQUESTS <driver_username>"

    driver_username = parts[1]
    driver_id = get_user_id(driver_username)
    if not driver_id:
        return "Unknown driver. Please LOGIN first."

    # Get driver profile (now returns dict)
    profile = get_driver_profile(driver_id)
    if not profile:
        return "No driver profile found. Please SET_PROFILE first."

    area = profile['area']

    # Get matching pending requests
    # Note: get_pending_requests_for_driver will need to be updated to work with daily schedules
    # For now, get all pending requests in the same area
    requests = get_pending_requests_for_driver(driver_id, area, 0, window=999999)

    if not requests:
        return "No pending requests found."

    # Format response with passenger ratings
    lines = [f"Found {len(requests)} pending request(s):"]
    for req in requests:
        # Convert minutes to HH:MM
        minutes = req["desired_minutes"]
        hh = minutes // 60
        mm = minutes % 60
        time_str = f"{hh:02d}:{mm:02d}"

        # Get passenger rating
        passenger_id = req.get('user_id')
        rating_str = "N/A"
        if passenger_id:
            avg_rating, num_ratings = get_average_rating(passenger_id)
            if avg_rating is not None:
                rating_str = f"{avg_rating}/5 ({num_ratings} ratings)"

        line = (f"ID={req['request_id']} user={req['username']} rating={rating_str} "
                f"time={time_str} day={req.get('day_of_week', 'N/A')} direction={req.get('direction', 'to_aub')} "
                f"city={req['city']} pickup={req['pickup_details']} "
                f"dest={req['destination']} karaoke={req['karaoke']}")
        lines.append(line)

    return "\n".join(lines)


def handle_list_all_drivers(parts):
    """
    List all drivers with their ratings and schedules.
    Usage: LIST_ALL_DRIVERS
    Returns: JSON-formatted list of all drivers with info and ratings
    """
    from Database.drivers_dao import get_all_drivers_with_ratings
    import json

    drivers = get_all_drivers_with_ratings()

    if not drivers:
        return "No drivers found."

    # Format response
    # Return JSON for easier parsing on client side
    return json.dumps(drivers)


def handle_get_history(parts):
    """
    Get ride history for a user.
    Usage: GET_HISTORY <username> [limit]
    Returns: Formatted list of past rides
    """
    if len(parts) < 2:
        return "Usage: GET_HISTORY <username> [limit]"

    username = parts[1]
    limit = 20 #show up to 20 rides (default limit)
    if len(parts) >= 3: #if there's a third argument, it's for the limit
        try:
            limit = int(parts[2])
        except ValueError:
            return "Invalid limit value."

    user_id = get_user_id(username)
    if not user_id:
        return "Unknown user. Please LOGIN first."

    rides = get_ride_history(user_id, limit)

    if not rides:
        return "No ride history found."

    # Format response
    lines = [f"Found {len(rides)} ride(s) in history:"]
    for ride in rides:
        # Convert minutes to HH:MM
        minutes = ride["desired_minutes"]
        hh = minutes // 60
        mm = minutes % 60
        time_str = f"{hh:02d}:{mm:02d}"

        role = "passenger" if ride["passenger_name"] == username else "driver"
        other = ride["driver_name"] if role == "passenger" else ride["passenger_name"]

        line = (f"ID={ride['request_id']} status={ride['status']} role={role} "
                f"with={other or 'N/A'} time={time_str} city={ride['city']} "
                f"dest={ride['destination']} date={ride['created_at'][:10] if ride['created_at'] else 'N/A'}")
        lines.append(line)

    return "\n".join(lines)


def handle_rate_ride(parts):
    """
    Rate a completed ride.
    Usage: RATE_RIDE <username> <request_id> <rating> [comment...]
    Returns: Success or error message
    """
    if len(parts) < 4:
        return "Usage: RATE_RIDE <username> <request_id> <rating> [comment]"

    username = parts[1]
    try:
        request_id = int(parts[2])
        rating = int(parts[3])
    except ValueError:
        return "Invalid request_id or rating."

    if not (1 <= rating <= 5):
        return "Rating must be between 1 and 5."

    comment = " ".join(parts[4:]) if len(parts) > 4 else ""

    # Get user ID
    rater_id = get_user_id(username)
    if not rater_id:
        return "Unknown user. Please LOGIN first."

    # Check if already rated
    if has_rated(request_id, rater_id):
        return f"You have already rated request {request_id}."

    # Get request details
    request = get_request_details(request_id)
    if not request:
        return "Request not found."

    passenger_id = request["user_id"]
    driver_id = request["assigned_driver_id"]
    status = request["status"]

    if status != "completed":
        return f"Cannot rate: request is not completed (status={status})."

    # Determine who to rate
    if rater_id == passenger_id and driver_id:
        # Passenger rating driver
        rated_id = driver_id
    elif rater_id == driver_id and passenger_id:
        # Driver rating passenger
        rated_id = passenger_id
    else:
        return "You are not part of this ride."

    # Add rating
    success = add_rating(request_id, rater_id, rated_id, rating, comment)

    if success:
        # Get updated average
        avg, count = get_average_rating(rated_id)
        rated_username = get_username_by_id(rated_id)
        return f"Rating submitted! {rated_username} now has {avg}/5 from {count} rating(s)."
    else:
        return "Failed to submit rating."


def handle_get_ratings(parts):
    """
    Get ratings for a user.
    Usage: GET_RATINGS <username>
    Returns: Average rating and list of recent ratings
    """
    if len(parts) < 2:
        return "Usage: GET_RATINGS <username>"

    username = parts[1]
    user_id = get_user_id(username)
    if not user_id:
        return "Unknown user."

    avg, count = get_average_rating(user_id)

    if count == 0:
        return f"{username} has no ratings yet."

    ratings = get_user_ratings(user_id, limit=10)

    lines = [f"{username}: {avg}/5 stars ({count} rating{'s' if count != 1 else ''})"]
    lines.append("")

    for r in ratings:
        stars = "⭐" * r["rating"]
        line = f"{stars} ({r['rating']}/5) by {r['rater_name']}"
        if r["comment"]:
            line += f' - "{r["comment"]}"'
        lines.append(line)

    return "\n".join(lines)


# ============================================================================
# JSON PROTOCOL HANDLERS
# ============================================================================

def handle_register_json(request):
    """Handle REGISTER command with JSON protocol."""
    username = request.get("username")
    password = request.get("password")
    real_name = request.get("real_name")
    email = request.get("email")

    if not all([username, password, real_name, email]):
        return {"status": "error", "message": "Missing required fields"}

    if " " in username or " " in password:
        return {"status": "error", "message": "Username and password must not contain spaces"}

    ok = add_user(username, password, real_name, email)
    if ok:
        uid = get_user_id(username)
        return {"status": "success", "message": "Registration successful", "user_id": uid}
    else:
        return {"status": "error", "message": "Username already exists or invalid"}


def handle_login_json(request):
    """Handle LOGIN command with JSON protocol."""
    username = request.get("username")
    password = request.get("password")

    if not username or not password:
        return {"status": "error", "message": "Missing username or password"}

    ok = check_login(username, password)
    if ok:
        uid = get_user_id(username)
        return {"status": "success", "message": "Login successful", "user_id": uid, "username": username}
    else:
        return {"status": "error", "message": "Invalid username or password"}


def handle_has_profile_json(request):
    """Handle HAS_PROFILE command with JSON protocol."""
    try:
        username = request.get("username")
        if not username:
            return {"status": "error", "message": "Missing username"}

        uid = get_user_id(username)
        if not uid:
            return {"status": "error", "message": "User not found", "has_profile": False}

        profile = get_driver_profile(uid)
        if profile:
            # profile is a dict with area and weekly schedule (to/from AUB)
            area = profile['area']

            # Return schedule info for to AUB
            schedule = {
                'Monday': profile.get('mon_depart'),
                'Tuesday': profile.get('tue_depart'),
                'Wednesday': profile.get('wed_depart'),
                'Thursday': profile.get('thu_depart'),
                'Friday': profile.get('fri_depart')
            }

            # Return schedule info for from AUB
            schedule_return = {
                'Monday': profile.get('mon_return'),
                'Tuesday': profile.get('tue_return'),
                'Wednesday': profile.get('wed_return'),
                'Thursday': profile.get('thu_return'),
                'Friday': profile.get('fri_return')
            }

            # Format schedules for display
            def format_schedule(sched):
                formatted = {}
                for day, minutes in sched.items():
                    if minutes is not None:
                        hours = minutes // 60
                        mins = minutes % 60
                        formatted[day] = f"{hours:02d}:{mins:02d}"
                    else:
                        formatted[day] = "off"
                return formatted

            return {
                "status": "success",
                "has_profile": True,
                "area": area,
                "schedule": format_schedule(schedule),
                "schedule_return": format_schedule(schedule_return)
            }
        return {"status": "success", "has_profile": False}
    except Exception as e:
        print(f"ERROR in handle_has_profile_json: {e}")
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": f"Internal error: {str(e)}", "has_profile": False}


def handle_set_profile_json(request):
    """Handle SET_PROFILE command with JSON protocol. Now supports daily schedule (Mon-Fri) with to/from AUB."""
    username = request.get("username")
    area = request.get("area")

    # schedule dict with days (to AUB)
    schedule = request.get("schedule")
    # return schedule (from AUB)
    schedule_return = request.get("schedule_return")

    if not all([username, area]):
        return {"status": "error", "message": "Missing required fields (username, area)"}

    uid = get_user_id(username)
    if not uid:
        return {"status": "error", "message": "User not found"}

    # Parse schedule
    def parse_day_time(time_str):
        if not time_str or time_str.lower() in ("off", "none", "-"):
            return None
        minutes = parse_hhmm_to_minutes(time_str)
        return minutes

    if schedule and isinstance(schedule, dict):
        # {Monday: "08:00", Tuesday: "off", ...}
        mon_depart = parse_day_time(schedule.get("Monday"))
        tue_depart = parse_day_time(schedule.get("Tuesday"))
        wed_depart = parse_day_time(schedule.get("Wednesday"))
        thu_depart = parse_day_time(schedule.get("Thursday"))
        fri_depart = parse_day_time(schedule.get("Friday"))
    else:
        # Old format: single time field
        time = request.get("time")
        if not time and not schedule_return:
            return {"status": "error", "message": "Missing schedule or time field"}

        if time:
            minutes = parse_hhmm_to_minutes(time)
            if minutes is None:
                return {"status": "error", "message": "Invalid time format. Use HH:MM"}
            # Apply same time to all days
            mon_depart = tue_depart = wed_depart = thu_depart = fri_depart = minutes
        else:
            mon_depart = tue_depart = wed_depart = thu_depart = fri_depart = None

    # Parse return schedule (from AUB)
    if schedule_return and isinstance(schedule_return, dict):
        mon_return = parse_day_time(schedule_return.get("Monday"))
        tue_return = parse_day_time(schedule_return.get("Tuesday"))
        wed_return = parse_day_time(schedule_return.get("Wednesday"))
        thu_return = parse_day_time(schedule_return.get("Thursday"))
        fri_return = parse_day_time(schedule_return.get("Friday"))
    else:
        mon_return = tue_return = wed_return = thu_return = fri_return = None

    # Get optional car information
    car_model = request.get("car_model")
    car_type = request.get("car_type")
    car_capacity = request.get("car_capacity")
    license_plate = request.get("license_plate")

    print(f"DEBUG: SET_PROFILE received - user: {username}, to_aub=[{mon_depart},{tue_depart},{wed_depart},{thu_depart},{fri_depart}], from_aub=[{mon_return},{tue_return},{wed_return},{thu_return},{fri_return}]")

    set_driver_profile(uid, area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart,
                      mon_return, tue_return, wed_return, thu_return, fri_return,
                      car_model, car_type, car_capacity, license_plate)

    return {"status": "success", "message": "Profile saved", "area": area,
            "schedule": {"Monday": mon_depart, "Tuesday": tue_depart, "Wednesday": wed_depart,
                        "Thursday": thu_depart, "Friday": fri_depart},
            "schedule_return": {"Monday": mon_return, "Tuesday": tue_return, "Wednesday": wed_return,
                               "Thursday": thu_return, "Friday": fri_return}}


def handle_go_online_json(request):
    """Handle GO_ONLINE command with JSON protocol."""
    username = request.get("username")
    if not username:
        return {"status": "error", "message": "Missing username"}

    uid = get_user_id(username)
    if not uid:
        return {"status": "error", "message": "User not found"}

    profile = get_driver_profile(uid)
    if not profile:
        return {"status": "error", "message": "No driver profile found. Please set your profile first"}

    set_driver_available(uid, 1)
    return {"status": "success", "message": "Driver is now ONLINE"}


def handle_go_offline_json(request):
    """Handle GO_OFFLINE command with JSON protocol."""
    username = request.get("username")
    if not username:
        return {"status": "error", "message": "Missing username"}

    uid = get_user_id(username)
    if not uid:
        return {"status": "error", "message": "User not found"}

    set_driver_available(uid, 0)
    return {"status": "success", "message": "Driver is now OFFLINE"}


def handle_set_contact_json(request):
    """Handle SET_CONTACT command with JSON protocol."""
    username = request.get("username")
    port = request.get("port")
    client_ip = request.get("client_ip")  # Set by server

    if not username or not port:
        return {"status": "error", "message": "Missing username or port"}

    uid = get_user_id(username)
    if not uid:
        return {"status": "error", "message": "User not found"}

    try:
        port = int(port)
        if not (1 <= port <= 65535):
            return {"status": "error", "message": "Invalid port number"}
    except:
        return {"status": "error", "message": "Invalid port format"}

    set_driver_contact(uid, client_ip, port)
    return {"status": "success", "message": "Contact saved", "ip": client_ip, "port": port}


def handle_request_ride_json(request):
    """Handle REQUEST_RIDE command with JSON protocol. Now supports direction, day, and manual driver selection."""
    username = request.get("username")
    area = request.get("area")
    time = request.get("time")
    city = request.get("city", "")
    pickup = request.get("pickup", "")
    destination = request.get("destination", "")
    karaoke = request.get("karaoke", False)
    direction = request.get("direction", "to_aub")  # New field
    day_of_week = request.get("day", "Monday")  # New field
    requested_driver = request.get("driver")  # New field: specific driver username

    if not all([username, area, time]):
        return {"status": "error", "message": "Missing required fields"}

    uid = get_user_id(username)
    if not uid:
        return {"status": "error", "message": "User not found"}

    minutes = parse_hhmm_to_minutes(time)
    if minutes is None:
        return {"status": "error", "message": "Invalid time format. Use HH:MM"}

    # Validate direction
    if direction not in ("to_aub", "from_aub"):
        return {"status": "error", "message": "Invalid direction. Use 'to_aub' or 'from_aub'"}

    # Get requested driver ID if specified
    requested_driver_id = None
    if requested_driver:
        requested_driver_id = get_user_id(requested_driver)
        if not requested_driver_id:
            return {"status": "error", "message": f"Driver '{requested_driver}' not found"}

    # Create request
    req_id = create_request(
        user_id=uid,
        area=area,
        desired_minutes=minutes,
        status="pending",
        city=city,
        pickup_details=pickup,
        destination=destination,
        karaoke=int(karaoke),
        direction=direction,
        day_of_week=day_of_week,
        requested_driver_id=requested_driver_id
    )

    # Find matching drivers
    if requested_driver_id:
        # Manual selection: only notify the requested driver
        driver_ids = [requested_driver_id]
    else:
        # Automatic matching with direction
        driver_ids = find_matching_drivers(area, minutes, day_of_week, direction=direction, window=15)
        driver_ids = [did for did in driver_ids if did != uid]

    driver_usernames = []
    for did in driver_ids:
        uname = get_username_by_id(did)
        if uname:
            driver_usernames.append(uname)

    return {
        "status": "success",
        "message": "Request created",
        "request_id": req_id,
        "matched_drivers": driver_usernames,
        "area": area,
        "time": time,
        "direction": direction,
        "day": day_of_week
    }


def handle_accept_ride_json(request):
    """Handle ACCEPT_RIDE command with JSON protocol."""
    username = request.get("username")  # driver
    request_id = request.get("request_id")

    if not username or request_id is None:
        return {"status": "error", "message": "Missing required fields"}

    driver_id = get_user_id(username)
    if not driver_id:
        return {"status": "error", "message": "Driver not found"}

    # Accept the request
    ok = accept_request(request_id, driver_id)
    if not ok:
        return {"status": "error", "message": "Failed to accept request"}

    # Get request details to find passenger
    req_details = get_request_details(request_id)
    if not req_details:
        return {"status": "error", "message": "Request not found"}

    passenger_id = req_details["user_id"]
    passenger_username = get_username_by_id(passenger_id)

    # Get driver contact
    contact_info = get_driver_contact(driver_id)
    contact_str = ""
    if contact_info:
        ip, port = contact_info
        contact_str = f"{ip}:{port}"

    # Get driver's average rating
    avg_rating, num_ratings = get_average_rating(driver_id)

    # Get driver's car information
    driver_profile = get_driver_profile(driver_id)
    print(f"DEBUG: Driver profile: {driver_profile}")
    car_model = None
    car_type = None
    car_capacity = None
    license_plate = None
    if driver_profile:
        # Handle both dict and tuple formats for backward compatibility
        if isinstance(driver_profile, dict):
            car_model = driver_profile.get('car_model')
            car_type = driver_profile.get('car_type')
            car_capacity = driver_profile.get('car_capacity')
            license_plate = driver_profile.get('license_plate')
        elif len(driver_profile) >= 6:
            car_model = driver_profile[2]
            car_type = driver_profile[3]
            car_capacity = driver_profile[4]
            license_plate = driver_profile[5]
        print(f"DEBUG: Car info extracted - model: {car_model}, type: {car_type}, capacity: {car_capacity}, plate: {license_plate}")

    # Mark driver as unavailable
    set_driver_available(driver_id, 0)

    return {
        "status": "success",
        "message": "Ride accepted",
        "request_id": request_id,
        "passenger": passenger_username,
        "contact": contact_str,
        "driver_rating": avg_rating,
        "driver_rating_count": num_ratings,
        "car_model": car_model,
        "car_type": car_type,
        "car_capacity": car_capacity,
        "license_plate": license_plate
    }


def handle_cancel_ride_json(request):
    """Handle CANCEL_RIDE command with JSON protocol."""
    username = request.get("username")
    request_id = request.get("request_id")
    reason = request.get("reason", "Canceled")

    if not username or request_id is None:
        return {"status": "error", "message": "Missing required fields"}

    user_id = get_user_id(username)
    if not user_id:
        return {"status": "error", "message": "User not found"}

    # Get request details
    req_details = get_request_details(request_id)
    if not req_details:
        return {"status": "error", "message": "Request not found"}

    passenger_id = req_details["user_id"]
    assigned_driver_id = req_details["assigned_driver_id"]
    status = req_details["status"]

    # Verify user can cancel
    if user_id != passenger_id and user_id != assigned_driver_id:
        return {"status": "error", "message": "You cannot cancel this request"}

    if status in ("completed", "canceled"):
        return {"status": "error", "message": f"Request already {status}"}

    # Cancel the request
    ok = set_status_canceled(request_id)
    if not ok:
        return {"status": "error", "message": "Failed to cancel request"}

    # Make driver available again if assigned
    other_user = None
    if assigned_driver_id:
        set_driver_available(assigned_driver_id, 1)
        is_driver = (user_id == assigned_driver_id)
        other_user = get_username_by_id(passenger_id if is_driver else assigned_driver_id)

    return {
        "status": "success",
        "message": "Ride canceled",
        "request_id": request_id,
        "other_user": other_user
    }


def handle_end_ride_json(request):
    """Handle END_RIDE command with JSON protocol."""
    username = request.get("username")  # driver
    request_id = request.get("request_id")

    if not username or request_id is None:
        return {"status": "error", "message": "Missing required fields"}

    driver_id = get_user_id(username)
    if not driver_id:
        return {"status": "error", "message": "Driver not found"}

    # Get request details
    req_details = get_request_details(request_id)
    if not req_details:
        return {"status": "error", "message": "Request not found"}

    passenger_id = req_details["user_id"]
    assigned_driver_id = req_details["assigned_driver_id"]

    if driver_id != assigned_driver_id:
        return {"status": "error", "message": "Only the assigned driver can end this ride"}

    # Mark as completed
    ok = set_status_completed(request_id, driver_id)
    if not ok:
        return {"status": "error", "message": "Failed to complete request"}

    # Free the driver
    set_driver_available(driver_id, 1)

    passenger_username = get_username_by_id(passenger_id)
    return {
        "status": "success",
        "message": "Ride completed",
        "request_id": request_id,
        "passenger": passenger_username
    }


def handle_list_requests_json(request):
    """Handle LIST_REQUESTS command with JSON protocol. Now includes passenger ratings."""
    username = request.get("username")
    if not username:
        return {"status": "error", "message": "Missing username"}

    driver_id = get_user_id(username)
    if not driver_id:
        return {"status": "error", "message": "Driver not found"}

    # Get driver's profile to find matching requests
    profile = get_driver_profile(driver_id)
    if not profile:
        return {"status": "error", "message": "Driver profile not found. Please set up your driver profile first."}

    # profile is now a dict
    area = profile['area']

    # Get all pending requests in the same area (simplified for now)
    requests_list = get_pending_requests_for_driver(driver_id, area, 0, window=999999)

    # Convert to JSON-friendly format with passenger ratings
    requests_json = []
    for r in requests_list:
        # Get passenger rating
        passenger_id = r.get('user_id')
        avg_rating, num_ratings = None, 0
        if passenger_id:
            avg_rating, num_ratings = get_average_rating(passenger_id)

        requests_json.append({
            "request_id": r["request_id"],
            "passenger": r["username"],
            "passenger_rating": avg_rating,
            "passenger_rating_count": num_ratings,
            "area": r["area"],
            "time_minutes": r["desired_minutes"],
            "city": r["city"],
            "pickup": r["pickup_details"],
            "destination": r["destination"],
            "karaoke": bool(r["karaoke"]),
            "direction": r.get("direction", "to_aub"),
            "day_of_week": r.get("day_of_week", "N/A")
        })

    return {
        "status": "success",
        "requests": requests_json
    }


def handle_list_all_drivers_json(request):
    """Handle LIST_ALL_DRIVERS command with JSON protocol."""
    from Database.drivers_dao import get_all_drivers_with_ratings

    drivers = get_all_drivers_with_ratings()

    return {
        "status": "success",
        "drivers": drivers
    }


def handle_get_history_json(request):
    """Handle GET_HISTORY command with JSON protocol."""
    username = request.get("username")
    if not username:
        return {"status": "error", "message": "Missing username"}

    user_id = get_user_id(username)
    if not user_id:
        return {"status": "error", "message": "User not found"}

    history = get_ride_history(user_id)

    # Convert to JSON-friendly format and determine role
    history_json = []
    for h in history:
        # Determine if user was passenger or driver
        is_passenger = (h["passenger_name"] == username)
        role = "passenger" if is_passenger else "driver"
        other_party = h["driver_name"] if is_passenger else h["passenger_name"]

        # Get rating for this specific ride (if exists)
        ride_rating = get_rating_for_request(h["request_id"])
        rating_info = None
        if ride_rating:
            rating_info = {
                "rating": ride_rating["rating"],
                "comment": ride_rating["comment"],
                "rater_name": ride_rating["rater_name"]
            }

        history_json.append({
            "request_id": h["request_id"],
            "area": h["area"],
            "time": f"{h['desired_minutes'] // 60:02d}:{h['desired_minutes'] % 60:02d}",
            "city": h["city"],
            "pickup": h["pickup_details"],
            "destination": h["destination"],
            "status": h["status"],
            "role": role,
            "with_user": other_party if other_party else "N/A",
            "date": h["created_at"][:10] if h["created_at"] else "N/A",
            "rating": rating_info
        })

    return {
        "status": "success",
        "history": history_json
    }


def handle_rate_ride_json(request):
    """Handle RATE_RIDE command with JSON protocol."""
    username = request.get("username")  # rater
    request_id = request.get("request_id")
    rating = request.get("rating")
    comment = request.get("comment", "")

    if not username or request_id is None or rating is None:
        return {"status": "error", "message": "Missing required fields"}

    rater_id = get_user_id(username)
    if not rater_id:
        return {"status": "error", "message": "User not found"}

    try:
        rating = int(rating)
        if not (1 <= rating <= 5):
            return {"status": "error", "message": "Rating must be between 1 and 5"}
    except:
        return {"status": "error", "message": "Invalid rating format"}

    # Get request details to find who to rate
    req_details = get_request_details(request_id)
    if not req_details:
        return {"status": "error", "message": "Request not found"}

    passenger_id = req_details["user_id"]
    driver_id = req_details["assigned_driver_id"]

    if not driver_id:
        return {"status": "error", "message": "No driver assigned to this request"}

    # Determine who is being rated
    if rater_id == passenger_id:
        rated_id = driver_id  # Passenger rating driver
    elif rater_id == driver_id:
        rated_id = passenger_id  # Driver rating passenger
    else:
        return {"status": "error", "message": "You are not part of this ride"}

    # Add rating
    ok = add_rating(request_id, rater_id, rated_id, rating, comment)
    if ok:
        return {"status": "success", "message": "Rating saved"}
    else:
        return {"status": "error", "message": "Failed to save rating (may already exist)"}


def handle_get_ratings_json(request):
    """Handle GET_RATINGS command with JSON protocol."""
    username = request.get("username")
    if not username:
        return {"status": "error", "message": "Missing username"}

    user_id = get_user_id(username)
    if not user_id:
        return {"status": "error", "message": "User not found"}

    avg, count = get_average_rating(user_id)
    ratings = get_user_ratings(user_id)

    # Convert ratings to JSON
    ratings_json = []
    for r in ratings:
        ratings_json.append({
            "rating": r["rating"],
            "comment": r["comment"],
            "rater": r["rater_name"],
            "created_at": r["created_at"]
        })

    return {
        "status": "success",
        "average": avg,
        "count": count,
        "ratings": ratings_json
    }

