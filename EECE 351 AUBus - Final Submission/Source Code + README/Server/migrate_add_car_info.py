"""
This file modifies the existing database to add the new car info fields without deleting any data — it's a safe migration script.
Migration script to add car information columns to driver_profiles table.
Run this once to update your existing database without losing data.
"""
import sqlite3
import os

DB_FILE = "app.db" # The SQLite database file used by server

def migrate():
    """Add car information columns to driver_profiles table.
        - car_model (TEXT)
        - car_type (TEXT)
        - car_capacity (INTEGER)
        - license_plate (TEXT)
        This prevents 'no such column' errors when the updated server expects
        these columns but the existing DB was created before they existed.
        """
    # Ensure database exists before modifying it
    if not os.path.exists(DB_FILE):
        print(f"Database file '{DB_FILE}' not found.")
        print("The database will be created automatically when you start the server.")
        return

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    # Check if columns already exist
    cur.execute("PRAGMA table_info(driver_profiles);")
    columns = [row[1] for row in cur.fetchall()]

    # Columns we want to add
    new_columns = {
        "car_model": "TEXT",
        "car_type": "TEXT",
        "car_capacity": "INTEGER",
        "license_plate": "TEXT"
    }

    added = [] # track which columns were actually added
    for col_name, col_type in new_columns.items():
         # Only add column if it does NOT already exist
        if col_name not in columns:
            try:
                cur.execute(f"ALTER TABLE driver_profiles ADD COLUMN {col_name} {col_type};")
                added.append(col_name)
                print(f"[OK] Added column: {col_name} ({col_type})")
            except sqlite3.OperationalError as e:
                print(f"[ERROR] Failed to add column {col_name}: {e}")
        else:
            print(f"[SKIP] Column {col_name} already exists, skipping")

    # Save changes only if we added columns
    if added:
        conn.commit()
        print(f"\n[SUCCESS] Migration complete! Added {len(added)} column(s).")
    else:
        print("\n[SUCCESS] No migration needed - all columns already exist.")

    conn.close()

# Run the migration only when this script is executed directly
# (not when imported by another file)
if __name__ == "__main__":
    # Visual header for cleaner CLI output
    print("=" * 60)
    print("Database Migration: Add Car Information Columns")
    print("=" * 60)
    # Execute the migration logic
    migrate()
    # Inform the user the update is done and the server can restart
    print("\nYou can now restart the server.")