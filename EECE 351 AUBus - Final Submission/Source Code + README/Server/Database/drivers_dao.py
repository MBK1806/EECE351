# Database/drivers_dao.py
from . import get_connection

def set_driver_profile(user_id, area, mon_depart=None, tue_depart=None, wed_depart=None, thu_depart=None, fri_depart=None,
                       mon_return=None, tue_return=None, wed_return=None, thu_return=None, fri_return=None,
                       car_model=None, car_type=None, car_capacity=None, license_plate=None):
    """
    Upsert driver profile with daily schedule (Mon-Fri) for both to AUB and from AUB.
    On first creation, availability defaults to 1 (available).
    When updating existing profile, sets available=1 to bring driver back online.

    Parameters:
        user_id: User ID
        area: Pickup area
        mon_depart, tue_depart, wed_depart, thu_depart, fri_depart: Departure time TO AUB in minutes for each day (nullable)
        mon_return, tue_return, wed_return, thu_return, fri_return: Return time FROM AUB in minutes for each day (nullable)
        car_model, car_type, car_capacity, license_plate: Vehicle info (optional)
    """
    conn = get_connection()
    cur = conn.cursor()

    # Try update first - also set available=1 when updating profile
    cur.execute(
        """UPDATE driver_profiles
           SET area = ?, mon_depart = ?, tue_depart = ?, wed_depart = ?, thu_depart = ?, fri_depart = ?,
               mon_return = ?, tue_return = ?, wed_return = ?, thu_return = ?, fri_return = ?,
               available = 1, car_model = ?, car_type = ?, car_capacity = ?, license_plate = ?
           WHERE user_id = ?;""",
        (area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart,
         mon_return, tue_return, wed_return, thu_return, fri_return,
         car_model, car_type, car_capacity, license_plate, user_id)
    )

    # If no rows updated, insert new profile
    if cur.rowcount == 0:
        # Insert fresh row with available=1 by default
        cur.execute(
            """
            INSERT INTO driver_profiles
                (user_id, area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart,
                 mon_return, tue_return, wed_return, thu_return, fri_return,
                 contact_ip, contact_port, available, car_model, car_type, car_capacity, license_plate)
            VALUES
                (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, 1, ?, ?, ?, ?);
            """,
            (user_id, area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart,
             mon_return, tue_return, wed_return, thu_return, fri_return,
             car_model, car_type, car_capacity, license_plate)
        )
        print(f"DEBUG: Created NEW driver profile for user_id={user_id}, area={area}, to_aub=[{mon_depart},{tue_depart},{wed_depart},{thu_depart},{fri_depart}], from_aub=[{mon_return},{tue_return},{wed_return},{thu_return},{fri_return}]")
    else:
        print(f"DEBUG: UPDATED driver profile for user_id={user_id}, area={area}, to_aub=[{mon_depart},{tue_depart},{wed_depart},{thu_depart},{fri_depart}], from_aub=[{mon_return},{tue_return},{wed_return},{thu_return},{fri_return}]")

    conn.commit()
    conn.close()
    return True


def find_matching_drivers(area, desired_minutes, day_of_week, direction='to_aub', window=15):
    """
    Return IDs of drivers in same area, within time window for specific day, and currently available.

    Parameters:
        area: Pickup area
        desired_minutes: Desired departure time in minutes
        day_of_week: Day name (Monday, Tuesday, Wednesday, Thursday, Friday)
        direction: Trip direction - 'to_aub' or 'from_aub' (default: 'to_aub')
        window: Time window in minutes (default 15)

    Returns:
        List of matching driver user_ids
    """
    low = desired_minutes - window
    high = desired_minutes + window
    conn = get_connection()
    cur = conn.cursor()

    # Map day name to column name based on direction
    if direction == 'from_aub':
        day_column_map = {
            'Monday': 'mon_return',
            'Tuesday': 'tue_return',
            'Wednesday': 'wed_return',
            'Thursday': 'thu_return',
            'Friday': 'fri_return'
        }
    else:  # to_aub (default)
        day_column_map = {
            'Monday': 'mon_depart',
            'Tuesday': 'tue_depart',
            'Wednesday': 'wed_depart',
            'Thursday': 'thu_depart',
            'Friday': 'fri_depart'
        }

    day_column = day_column_map.get(day_of_week)
    if not day_column: #doesn't exist
        print(f"DEBUG find_matching_drivers: Invalid day_of_week={day_of_week}")
        conn.close()
        return []

    # Debug: show ALL driver profiles
    cur.execute("SELECT user_id, area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart, mon_return, tue_return, wed_return, thu_return, fri_return, available FROM driver_profiles;")
    all_drivers = cur.fetchall()
    print(f"DEBUG find_matching_drivers: All driver profiles in DB:")
    for d in all_drivers:
        print(f"  user_id={d[0]}, area={d[1]}, to_aub=[{d[2]},{d[3]},{d[4]},{d[5]},{d[6]}], from_aub=[{d[7]},{d[8]},{d[9]},{d[10]},{d[11]}], available={d[12]}")

    # Find matching drivers for specific day and direction (case-insensitive area matching)
    query = f"""
        SELECT user_id
        FROM driver_profiles
        WHERE LOWER(area) = LOWER(?)
          AND {day_column} BETWEEN ? AND ?
          AND {day_column} IS NOT NULL
          AND available = 1;
    """
    cur.execute(query, (area, low, high))
    rows = cur.fetchall()
    print(f"DEBUG find_matching_drivers: Looking for area={area}, day={day_of_week}, direction={direction}, time between {low} and {high}")
    print(f"DEBUG find_matching_drivers: Found {len(rows)} matching drivers: {[r[0] for r in rows]}")
    conn.close()
    return [r[0] for r in rows] # return list of driver IDs


def set_driver_contact(user_id, contact_ip, contact_port):
    """
    Save (or create) the driver's contact info for P2P.
    """
    conn = get_connection()
    cur = conn.cursor()
    # Try updating
    cur.execute(
        "UPDATE driver_profiles SET contact_ip = ?, contact_port = ? WHERE user_id = ?;",
        (contact_ip, contact_port, user_id)
    )

    # If no existing row, create bare profile
    if cur.rowcount == 0:
        # create minimal row if profile was not set yet
        cur.execute(
            """
            INSERT INTO driver_profiles
                (user_id, area, depart_minutes, contact_ip, contact_port, available)
            VALUES (?, 'UNKNOWN', 0, ?, ?, 1);
            """,
            (user_id, contact_ip, contact_port)
        )
    conn.commit()
    conn.close()
    return True


def get_driver_contact(user_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT contact_ip, contact_port FROM driver_profiles WHERE user_id = ?;",
        (user_id,)
    )
    row = cur.fetchone()
    conn.close()
    if row and row[0] and row[1]:
        return (row[0], row[1]) # valid contact info
    return None


def set_driver_available(user_id, available: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE driver_profiles SET available = ? WHERE user_id = ?;",
        (1 if available else 0, user_id)
    )
    conn.commit()
    conn.close()


def get_driver_profile(user_id):
    """
    Get driver profile for a user including daily schedule (to/from AUB).

    Returns dict with profile data or None if no profile exists.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT area, mon_depart, tue_depart, wed_depart, thu_depart, fri_depart,
                  mon_return, tue_return, wed_return, thu_return, fri_return,
                  car_model, car_type, car_capacity, license_plate, available
           FROM driver_profiles WHERE user_id = ?;""",
        (user_id,)
    )
    row = cur.fetchone()
    conn.close()

    if row:
        return {
            'area': row[0],
            'mon_depart': row[1],
            'tue_depart': row[2],
            'wed_depart': row[3],
            'thu_depart': row[4],
            'fri_depart': row[5],
            'mon_return': row[6],
            'tue_return': row[7],
            'wed_return': row[8],
            'thu_return': row[9],
            'fri_return': row[10],
            'car_model': row[11],
            'car_type': row[12],
            'car_capacity': row[13],
            'license_plate': row[14],
            'available': row[15]
        }
    return None


def get_driver_schedule(user_id):
    """
    Get driver's weekly schedule.

    Returns dict: {'Monday': minutes, 'Tuesday': minutes, ...} or None if no profile exists.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT mon_depart, tue_depart, wed_depart, thu_depart, fri_depart FROM driver_profiles WHERE user_id = ?;",
        (user_id,)
    )
    row = cur.fetchone()
    conn.close()

    if row:
        return {
            'Monday': row[0],
            'Tuesday': row[1],
            'Wednesday': row[2],
            'Thursday': row[3],
            'Friday': row[4]
        }
    return None


def get_all_drivers_with_ratings():
    """
    Get all driver profiles with their average ratings.

    Returns list of dicts with driver info and ratings.
    """
    from . import ratings_dao

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT dp.user_id, u.username, u.real_name, dp.area,
               dp.mon_depart, dp.tue_depart, dp.wed_depart, dp.thu_depart, dp.fri_depart,
               dp.car_model, dp.car_type, dp.available
        FROM driver_profiles dp
        JOIN users u ON dp.user_id = u.id
        ORDER BY u.username;
    """)
    rows = cur.fetchall()
    conn.close()

    drivers = []
    for row in rows:
        user_id = row[0]
        avg_rating, num_ratings = ratings_dao.get_average_rating(user_id)

        drivers.append({
            'user_id': user_id,
            'username': row[1],
            'real_name': row[2],
            'area': row[3],
            'mon_depart': row[4],
            'tue_depart': row[5],
            'wed_depart': row[6],
            'thu_depart': row[7],
            'fri_depart': row[8],
            'car_model': row[9],
            'car_type': row[10],
            'available': row[11],
            'avg_rating': avg_rating,
            'num_ratings': num_ratings
        })

    return drivers
