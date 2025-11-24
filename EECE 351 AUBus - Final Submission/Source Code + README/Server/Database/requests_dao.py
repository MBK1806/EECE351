# Database/requests_dao.py
from . import get_connection



def create_request(user_id, area, desired_minutes, status,
                   city="", pickup_details="", destination="", karaoke=0,
                   direction="to_aub", day_of_week=None, requested_driver_id=None):
    """
    Create a new ride request with enhanced fields.

    Parameters:
        user_id: Passenger user ID
        area: Pickup/destination area
        desired_minutes: Desired time in minutes
        status: Request status (pending, in_progress, completed, canceled)
        city, pickup_details, destination: Location details
        karaoke: Karaoke carpool option (0 or 1)
        direction: 'to_aub' or 'from_aub'
        day_of_week: Day name (Monday, Tuesday, etc.)
        requested_driver_id: Specific driver requested (nullable, for manual selection)

    Returns:
        Request ID
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ride_requests (
            user_id, area, desired_minutes, status,
            city, pickup_details, destination, karaoke,
            direction, day_of_week, requested_driver_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (user_id, area, desired_minutes, status,
         city, pickup_details, destination, int(karaoke),
         direction, day_of_week, requested_driver_id)
    )
    conn.commit()
    req_id = cur.lastrowid # ID of the newly created request
    conn.close()
    return req_id


def get_request_details(request_id):
    """
    Return full ride request details.

    Returns a dict with:
      {
        'request_id': int,
        'user_id': int,
        'status': str,
        'assigned_driver_id': int or None,
        'area': str,
        'desired_minutes': int,
        'city': str,
        'pickup_details': str,
        'destination': str,
        'karaoke': int
      }
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            request_id,
            user_id,
            status,
            assigned_driver_id,
            area,
            desired_minutes,
            city,
            pickup_details,
            destination,
            karaoke,
            direction,
            day_of_week,
            requested_driver_id
        FROM ride_requests
        WHERE request_id = ?;
    """, (request_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return None

    return {
        "request_id": row[0],
        "user_id": row[1],
        "status": row[2],
        "assigned_driver_id": row[3],
        "area": row[4],
        "desired_minutes": row[5],
        "city": row[6],
        "pickup_details": row[7],
        "destination": row[8],
        "karaoke": row[9],
        "direction": row[10],
        "day_of_week": row[11],
        "requested_driver_id": row[12],
    }



def set_status_canceled(request_id):
    """
    Set a request's status to 'canceled' if it is still active
    (pending / accepted / in_progress).

    Returns True if one row was updated, else False.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE ride_requests SET status = 'canceled' WHERE request_id = ? AND status IN ('pending','accepted','in_progress');",
        (request_id,)
    )
    changed = (cur.rowcount == 1)
    conn.commit()
    conn.close()
    return changed


def set_status_completed(request_id, driver_id):
    """
    Mark a request as 'completed' for a specific driver.

    Only works if:
      - the ride is currently 'in_progress'
      - the assigned_driver_id matches driver_id

    Returns True if one row was updated, else False.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE ride_requests
        SET status = 'completed', completed_at = CURRENT_TIMESTAMP
        WHERE request_id = ?
          AND status = 'in_progress'
          AND assigned_driver_id = ?;
        """,
        (request_id, driver_id)
    )
    changed = (cur.rowcount == 1)
    conn.commit()
    conn.close()
    return changed

def get_request_by_id(request_id):
    """
    Fetch a single ride request by ID.
    Returns a tuple with:
      (request_id, user_id, status, assigned_driver_id, area,
       desired_minutes, city, pickup_details, destination, karaoke)
    or None if not found.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            request_id,
            user_id,
            status,
            assigned_driver_id,
            area,
            desired_minutes,
            city,
            pickup_details,
            destination,
            karaoke
        FROM ride_requests
        WHERE request_id = ?;
    """, (request_id,))
    row = cur.fetchone()
    conn.close()
    return row  # tuple or None


#accept only if still pending
def accept_request(request_id, driver_id):
    """
    Accept a request as a driver.

    Logic:
    - Only change status if the ride is currently 'pending'
    - Set status -> 'in_progress'
    - Set assigned_driver_id and accepted_at timestamp

    Returns True if one row was updated, else False.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE ride_requests
        SET status = 'in_progress',
            assigned_driver_id = ?,
            accepted_at = CURRENT_TIMESTAMP
        WHERE request_id = ?
          AND status = 'pending';
        """,
        (driver_id, request_id)
    )
    changed = (cur.rowcount == 1)
    conn.commit()
    conn.close()
    return changed


def get_pending_requests_for_driver(driver_id, area, depart_minutes, window=15):
    """
    Get all PENDING ride requests that match a driver's profile.

    - Matches on:
        * same area
        * desired_minutes within [depart_minutes - window, depart_minutes + window]
    - Joins with users table to include passenger username.
    - Returns a list of dicts, each with request details.
    """
    low = depart_minutes - window
    high = depart_minutes + window

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            r.request_id,
            r.user_id,
            u.username,
            r.area,
            r.desired_minutes,
            r.city,
            r.pickup_details,
            r.destination,
            r.karaoke,
            r.created_at,
            r.direction,
            r.day_of_week
        FROM ride_requests r
        JOIN users u ON r.user_id = u.id
        WHERE r.status = 'pending'
          AND r.area = ?
          AND r.desired_minutes BETWEEN ? AND ?
        ORDER BY r.created_at DESC;
    """, (area, low, high))

    rows = cur.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append({
            "request_id": row[0],
            "user_id": row[1],
            "username": row[2],
            "area": row[3],
            "desired_minutes": row[4],
            "city": row[5],
            "pickup_details": row[6],
            "destination": row[7],
            "karaoke": row[8],
            "created_at": row[9],
            "direction": row[10],
            "day_of_week": row[11],
        })

    return results


def get_ride_history(user_id, limit=20):
    """
    Get ride history for a user, both:
      - as passenger (r.user_id)
      - as driver (r.assigned_driver_id)

    Returns a list of dicts with:
      - request_id, status, area, times
      - pickup/destination fields
      - passenger_name, driver_name
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            r.request_id,
            r.status,
            r.area,
            r.desired_minutes,
            r.city,
            r.pickup_details,
            r.destination,
            r.created_at,
            r.accepted_at,
            r.completed_at,
            passenger.username as passenger_name,
            driver.username as driver_name
        FROM ride_requests r
        LEFT JOIN users passenger ON r.user_id = passenger.id
        LEFT JOIN users driver ON r.assigned_driver_id = driver.id
        WHERE r.user_id = ? OR r.assigned_driver_id = ?
        ORDER BY r.created_at DESC
        LIMIT ?;
    """, (user_id, user_id, limit))

    rows = cur.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append({
            "request_id": row[0],
            "status": row[1],
            "area": row[2],
            "desired_minutes": row[3],
            "city": row[4],
            "pickup_details": row[5],
            "destination": row[6],
            "created_at": row[7],
            "accepted_at": row[8],
            "completed_at": row[9],
            "passenger_name": row[10],
            "driver_name": row[11],
        })

    return results
