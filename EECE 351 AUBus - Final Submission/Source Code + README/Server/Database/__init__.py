# Database/__init__.py
import sqlite3
import os

DB_FILE = "app.db"   # delete this file once to recreate tables with the new schema

def get_connection():
    """Get database connection with error handling."""
    try:
        conn = sqlite3.connect(DB_FILE)
        # Test if database is writable
        conn.execute("PRAGMA journal_mode=WAL")  # Write-Ahead Logging for better concurrency
        return conn
    except sqlite3.OperationalError as e:
        print(f"ERROR: Cannot access database: {e}")
        print(f"Database file: {os.path.abspath(DB_FILE)}")
        print("Please check file permissions - database must be writable")
        raise

def initialize_database():
    """Initialize database schema with permission checking."""
    # Check if database file exists and is writable
    if os.path.exists(DB_FILE):
        # DB exists -> make sure it is writable
        if not os.access(DB_FILE, os.W_OK):
            print(f"ERROR: Database file '{DB_FILE}' is READ-ONLY!")
            print(f"Location: {os.path.abspath(DB_FILE)}")
            print("Fix: Right-click the file → Properties → Uncheck 'Read-only'")
            raise PermissionError(f"Database file '{DB_FILE}' is read-only")
        print(f"Database file found: {os.path.abspath(DB_FILE)}")
    else:
        # DB does not exist -> ensure directory is writable
        db_dir = os.path.dirname(os.path.abspath(DB_FILE)) or "."
        if not os.access(db_dir, os.W_OK):
            print(f"ERROR: Cannot create database in '{db_dir}' - directory is read-only!")
            raise PermissionError(f"Directory '{db_dir}' is not writable")
        print(f"Creating new database: {os.path.abspath(DB_FILE)}")

    conn = get_connection()
    cur = conn.cursor()

    # Always keep foreign-key constraints enabled (good practice)
    cur.execute("PRAGMA foreign_keys = ON;")

    # ----- USERS -----
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            real_name TEXT NOT NULL,
            password TEXT NOT NULL,
            email TEXT NOT NULL
        );
    """)

    # ----- DRIVER PROFILES -----
    # includes contact info for P2P and an availability flag
    # and daily schedule (Mon-Fri) with separate to/from AUB times
    cur.execute("""
        CREATE TABLE IF NOT EXISTS driver_profiles (
            user_id INTEGER PRIMARY KEY,
            area TEXT NOT NULL,
            depart_minutes INTEGER,
            mon_depart INTEGER,
            tue_depart INTEGER,
            wed_depart INTEGER,
            thu_depart INTEGER,
            fri_depart INTEGER,
            mon_return INTEGER,
            tue_return INTEGER,
            wed_return INTEGER,
            thu_return INTEGER,
            fri_return INTEGER,
            contact_ip   TEXT,
            contact_port INTEGER,
            available INTEGER NOT NULL DEFAULT 1,
            car_model TEXT,
            car_type TEXT,
            car_capacity INTEGER,
            license_plate TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
    """)

    # ----- RIDE REQUESTS -----
    # includes lifecycle fields so you can track progress without ALTERs later
    # and bidirectional trips (to/from AUB), day selection, and manual driver selection
    cur.execute("""
    CREATE TABLE IF NOT EXISTS ride_requests (
        request_id INTEGER PRIMARY KEY AUTOINCREMENT,

        user_id INTEGER NOT NULL,               -- passenger (foreign key)
        area TEXT NOT NULL,                     -- matching region / zone
        desired_minutes INTEGER NOT NULL,       -- pickup time in minutes
        status TEXT NOT NULL DEFAULT 'pending', -- pending | accepted | in_progress | completed | canceled

        assigned_driver_id INTEGER,             -- driver who accepted (nullable)
        accepted_at  DATETIME,
        started_at   DATETIME,
        completed_at DATETIME,
        created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,

        -- 🆕 GUI-linked fields:
        city TEXT NOT NULL,                     -- user's selected city
        pickup_details TEXT NOT NULL,           -- landmark / building
        destination TEXT NOT NULL,              -- chosen AUB gate / destination
        karaoke INTEGER DEFAULT 0,              -- 1 if Karaoke Carpool checked, else 0

        -- 🆕 Enhanced features:
        direction TEXT DEFAULT 'to_aub',        -- 'to_aub' or 'from_aub'
        day_of_week TEXT,                       -- 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
        requested_driver_id INTEGER,            -- for manual driver selection (nullable)

        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (assigned_driver_id) REFERENCES users(id) ON DELETE SET NULL,
        FOREIGN KEY (requested_driver_id) REFERENCES users(id) ON DELETE SET NULL
    );
""")


    # ----- RATINGS -----
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ratings (
            rating_id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id INTEGER NOT NULL,
            rater_id INTEGER NOT NULL,
            rated_id INTEGER NOT NULL,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            comment TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (request_id) REFERENCES ride_requests(request_id) ON DELETE CASCADE,
            FOREIGN KEY (rater_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (rated_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(request_id, rater_id)
        );
    """)

    conn.commit()

    # ----- MIGRATIONS -----
    # Apply migrations for existing databases
    try:
        migrate_database(conn)
    except Exception as e:
        print(f"Migration warning: {e}")

    conn.close()


def migrate_database(conn):
    """
    Apply migrations to existing database to add new columns. (changing table)
    This is safe to run multiple times - it checks if columns exist first.
    """
    cur = conn.cursor()

    # Check if we need to migrate driver_profiles
    cur.execute("PRAGMA table_info(driver_profiles)")
    columns = [row[1] for row in cur.fetchall()]

    # Add daily schedule columns if they don't exist
    if 'mon_depart' not in columns:
        print("Migrating driver_profiles: adding daily schedule columns...")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN mon_depart INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN tue_depart INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN wed_depart INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN thu_depart INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN fri_depart INTEGER")

        # Migrate existing data: copy depart_minutes to all 5 days
        cur.execute("""
            UPDATE driver_profiles
            SET mon_depart = depart_minutes,
                tue_depart = depart_minutes,
                wed_depart = depart_minutes,
                thu_depart = depart_minutes,
                fri_depart = depart_minutes
            WHERE depart_minutes IS NOT NULL
        """)
        print("Migration complete: existing schedules copied to all weekdays")

    # Add return schedule columns (from AUB) if they don't exist
    if 'mon_return' not in columns:
        print("Migrating driver_profiles: adding return schedule columns...")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN mon_return INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN tue_return INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN wed_return INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN thu_return INTEGER")
        cur.execute("ALTER TABLE driver_profiles ADD COLUMN fri_return INTEGER")
        print("Migration complete: return schedule columns added")

    # Check if we need to migrate ride_requests
    cur.execute("PRAGMA table_info(ride_requests)")
    columns = [row[1] for row in cur.fetchall()]

    # Add direction, day_of_week, requested_driver_id if they don't exist
    if 'direction' not in columns:
        print("Migrating ride_requests: adding direction column...")
        cur.execute("ALTER TABLE ride_requests ADD COLUMN direction TEXT DEFAULT 'to_aub'")
        cur.execute("UPDATE ride_requests SET direction = 'to_aub' WHERE direction IS NULL")

    if 'day_of_week' not in columns:
        print("Migrating ride_requests: adding day_of_week column...")
        cur.execute("ALTER TABLE ride_requests ADD COLUMN day_of_week TEXT")
        # If the day_of_week column doesn't exist yet, add it and fill it for existing rows by deriving the weekday name from created_at (Sunday–Saturday).
        cur.execute("""
            UPDATE ride_requests
            SET day_of_week = CASE CAST(strftime('%w', created_at) AS INTEGER)
                WHEN 0 THEN 'Sunday'
                WHEN 1 THEN 'Monday'
                WHEN 2 THEN 'Tuesday'
                WHEN 3 THEN 'Wednesday'
                WHEN 4 THEN 'Thursday'
                WHEN 5 THEN 'Friday'
                WHEN 6 THEN 'Saturday'
            END
            WHERE day_of_week IS NULL
        """)

    if 'requested_driver_id' not in columns:
        print("Migrating ride_requests: adding requested_driver_id column...")
        cur.execute("ALTER TABLE ride_requests ADD COLUMN requested_driver_id INTEGER")

    conn.commit()
    print("Database migrations completed successfully")
