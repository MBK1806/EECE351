# migrate_database.py
# Migration script to add new columns to existing database
# Its purpose is to upgrade old AUBus database schema without deleting or losing any data

import sqlite3
import os

DB_FILE = "app.db" # Name of the database file used by AUBus

def migrate():
    """Add missing columns to existing tables."""

    # Make sure the DB exists. If not, no migration is needed.
    if not os.path.exists(DB_FILE):
        print(f"Database file '{DB_FILE}' not found. No migration needed.")
        print("The database will be created automatically when you run the server.")
        return

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    print("Starting database migration...")

    # Get existing columns in ride_requests table
    cur.execute("PRAGMA table_info(ride_requests);")
    existing_columns = [row[1] for row in cur.fetchall()] # row[1] = column name
    print(f"Existing columns in ride_requests: {existing_columns}")

    migrations_applied = 0  # Count how many changes we perform

    # Add city column if it doesn't exist
    if "city" not in existing_columns:
        print("Adding 'city' column...")
        try:
            cur.execute("ALTER TABLE ride_requests ADD COLUMN city TEXT NOT NULL DEFAULT 'Beirut';")
            migrations_applied += 1
            print("✓ Added 'city' column")
        except sqlite3.OperationalError as e:
            print(f"✗ Failed to add 'city': {e}")
    else:
        print("✓ 'city' column already exists")

    # Add pickup_details column if it doesn't exist
    if "pickup_details" not in existing_columns:
        print("Adding 'pickup_details' column...")
        try:
            cur.execute("ALTER TABLE ride_requests ADD COLUMN pickup_details TEXT NOT NULL DEFAULT 'Not specified';")
            migrations_applied += 1
            print("✓ Added 'pickup_details' column")
        except sqlite3.OperationalError as e:
            print(f"✗ Failed to add 'pickup_details': {e}")
    else:
        print("✓ 'pickup_details' column already exists")

    # Add destination column if it doesn't exist
    if "destination" not in existing_columns:
        print("Adding 'destination' column...")
        try:
            cur.execute("ALTER TABLE ride_requests ADD COLUMN destination TEXT NOT NULL DEFAULT 'AUB Main Gate';")
            migrations_applied += 1
            print("✓ Added 'destination' column")
        except sqlite3.OperationalError as e:
            print(f"✗ Failed to add 'destination': {e}")
    else:
        print("✓ 'destination' column already exists")

    # Add karaoke column if it doesn't exist
    if "karaoke" not in existing_columns:
        print("Adding 'karaoke' column...")
        try:
            cur.execute("ALTER TABLE ride_requests ADD COLUMN karaoke INTEGER DEFAULT 0;")
            migrations_applied += 1
            print("✓ Added 'karaoke' column")
        except sqlite3.OperationalError as e:
            print(f"✗ Failed to add 'karaoke': {e}")
    else:
        print("✓ 'karaoke' column already exists")

    # Check if ratings table exists, if not create it
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ratings';")
    if not cur.fetchone():
        print("Creating 'ratings' table...")
        try:
            cur.execute("""
                CREATE TABLE ratings (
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
            migrations_applied += 1
            print("✓ Created 'ratings' table")
        except sqlite3.OperationalError as e:
            print(f"✗ Failed to create 'ratings' table: {e}")
    else:
        print("✓ 'ratings' table already exists")

    # Check if driver_profiles has available column
    cur.execute("PRAGMA table_info(driver_profiles);")
    driver_columns = [row[1] for row in cur.fetchall()]

    if "available" not in driver_columns:
        print("Adding 'available' column to driver_profiles...")
        try:
            cur.execute("ALTER TABLE driver_profiles ADD COLUMN available INTEGER NOT NULL DEFAULT 1;")
            migrations_applied += 1
            print("✓ Added 'available' column to driver_profiles")
        except sqlite3.OperationalError as e:
            print(f"✗ Failed to add 'available': {e}")
    else:
        print("✓ 'available' column already exists in driver_profiles")

    # Commit changes (save)
    conn.commit()
    conn.close()

    # Summary
    print(f"\n{'='*50}")
    if migrations_applied > 0:
        print(f"✓ Migration completed successfully!")
        print(f"  {migrations_applied} change(s) applied to the database.")
    else:
        print("✓ Database is already up to date. No changes needed.")
    print(f"{'='*50}\n")

# Run the migration only when this script is executed directly
if __name__ == "__main__":
    migrate()
