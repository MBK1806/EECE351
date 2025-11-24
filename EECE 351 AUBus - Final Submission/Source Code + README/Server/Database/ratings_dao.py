# Database/ratings_dao.py
from . import get_connection


def add_rating(request_id, rater_id, rated_id, rating, comment=""):
    """
    Add a rating for a completed ride.

    Args:
        request_id: The ride request ID
        rater_id: User giving the rating
        rated_id: User being rated
        rating: Rating value (1-5)
        comment: Optional comment

    Returns:
        True if successful, False if already rated
    """

    # Validate rating boundaries
    if not (1 <= rating <= 5):
        return False

    conn = get_connection()
    cur = conn.cursor()

    try:
        cur.execute(
            """
            INSERT INTO ratings (request_id, rater_id, rated_id, rating, comment)
            VALUES (?, ?, ?, ?, ?);
            """,
            (request_id, rater_id, rated_id, rating, comment)
        )
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        # UNIQUE(request_id, rater_id) constraint may trigger this
        print(f"Rating error: {e}")
        conn.close()
        return False


def get_average_rating(user_id):
    """
    Get average rating for a user.

    Returns:
        (average_rating, total_ratings) or (None, 0) if no ratings
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT AVG(rating), COUNT(*)
        FROM ratings
        WHERE rated_id = ?;
        """,
        (user_id,)
    )

    row = cur.fetchone()
    conn.close()

    # row = (average, count)
    if row and row[1] > 0:
        return (round(row[0], 2), row[1])
    return (None, 0)


def get_user_ratings(user_id, limit=20):
    """
    Get all ratings RECEIVED by a user.

    Returns a list of dicts:
        {
            rating_id,
            request_id,
            rating,
            comment,
            created_at,
            rater_name
        }
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            r.rating_id,
            r.request_id,
            r.rating,
            r.comment,
            r.created_at,
            u.username as rater_name
        FROM ratings r
        JOIN users u ON r.rater_id = u.id
        WHERE r.rated_id = ?
        ORDER BY r.created_at DESC
        LIMIT ?;
        """,
        (user_id, limit)
    )

    rows = cur.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append({
            "rating_id": row[0],
            "request_id": row[1],
            "rating": row[2],
            "comment": row[3],
            "created_at": row[4],
            "rater_name": row[5],
        })

    return results


def get_rating_for_request(request_id):
    """
    Get the rating for a specific ride request (if it exists).

    Returns:
        Dict with rating details or None if no rating exists
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            r.rating,
            r.comment,
            u.username as rater_name
        FROM ratings r
        JOIN users u ON r.rater_id = u.id
        WHERE r.request_id = ?
        LIMIT 1;
        """,
        (request_id,)
    )

    row = cur.fetchone()
    conn.close()

    if row:
        return {
            "rating": row[0],
            "comment": row[1],
            "rater_name": row[2]
        }
    return None


def has_rated(request_id, rater_id):
    """
    Check whether a user has already rated a ride request.

    Returns:
        True  -> rating exists
        False -> not yet rated
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT COUNT(*) FROM ratings WHERE request_id = ? AND rater_id = ?;",
        (request_id, rater_id)
    )

    count = cur.fetchone()[0]
    conn.close()

    return count > 0
