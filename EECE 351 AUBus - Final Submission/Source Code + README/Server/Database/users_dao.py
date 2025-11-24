# database/users_dao.py
# Handles database operations related to the users table.

import sqlite3
import hashlib
from . import get_connection  # Reuse DB connection helper from database/__init__.py


def hash_password(password):
    """
    Convert a plain-text password into a SHA-256 hash string.

    We never store raw passwords in the database. Instead, we store a hash,
    and compare hashes during login.
    """
    return hashlib.sha256(password.encode()).hexdigest()


def add_user(username, password, real_name, email):
    """
    Insert a new user into the users table.

    Returns:
        True  -> if the user was created successfully
        False -> if username/password is missing OR the username already exists
    """
    # Basic validation: username and password must not be empty
    if not username or not password:
        return False

    conn = get_connection()  # function needed from __init__ to connect to database
    cursor = conn.cursor()

    # Hash the password before storing it
    hashed_pw = hash_password(password)

    try:
        cursor.execute(
            "INSERT INTO users (username, password, real_name, email) VALUES (?, ?, ?, ?);",  # placeholder values (?,?)
            (username, hashed_pw, real_name, email)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        # This usually means the username is already taken (UNIQUE constraint)
        return False
    finally:
        conn.close()


def check_login(username, password):
    """
    Check whether the provided username + password are valid.

    - Hashes the provided password.
    - Compares (username, hashed_password) against the DB.
    Returns:
        True  -> if a matching user exists
        False -> otherwise
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Hash the incoming password before checking (so comparison is hash vs hash)
    hashed_pw = hash_password(password)

    cursor.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?;",
        (username, hashed_pw)
    )

    result = cursor.fetchone()
    conn.close()

    # If any row is returned, credentials are valid
    return result is not None


def get_user_id(username):
    """
    Get a user's numeric ID from their username.

    Returns:
        user_id (int) if found
        None          if not found
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM users WHERE username = ?;", (username,))
    result = cursor.fetchone()

    conn.close()
    return result[0] if result else None

def get_username_by_id(user_id):
    """
    Get a username from a numeric user ID.

    Returns:
        username (str) if found
        None           if not found
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username FROM users WHERE id = ?;", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None
