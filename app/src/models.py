from db import get_connection


def create_scan(filename, filepath):
    """Insert a new scan record with status='pending'. Returns the new id."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO scans (filename, filepath) VALUES (%s, %s) RETURNING id",
                (filename, filepath)
            )
            new_id = cur.fetchone()[0]
        conn.commit()
    return new_id


def get_scan(scan_id):
    """Fetch a single scan by id. Returns None if not found."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, filename, filepath, sha256, status, verdict_reason, created_at, updated_at "
                "FROM scans WHERE id = %s",
                (scan_id,)
            )
            row = cur.fetchone()
    return row


def get_pending_scans():
    """Fetch all scans with status='pending'. Used by the worker to find work."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, filename, filepath FROM scans WHERE status = 'pending'"
            )
            rows = cur.fetchall()
    return rows


def update_scan_result(scan_id, sha256, status, verdict_reason):
    """Update a scan after the worker finishes processing it."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE scans "
                "SET sha256 = %s, status = %s, verdict_reason = %s, updated_at = NOW() "
                "WHERE id = %s",
                (sha256, status, verdict_reason, scan_id)
            )
        conn.commit()

def get_finished_scans():
    """All scans that have a verdict. Used by the analytics export."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, filename, sha256, status, verdict_reason, created_at, updated_at "
                "FROM scans WHERE status IN ('clean', 'flagged')"
            )
            return cur.fetchall()
