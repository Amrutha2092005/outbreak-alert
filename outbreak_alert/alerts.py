"""Matching notices to subscribers and recording deliveries.

All the database logic for alerts lives here so it can be tested
without going through the web layer.
"""


def deliver_notice(db, notice_id):
    """Create one alert per subscriber of the notice's district.

    Subscribers are matched by district ID. INSERT OR IGNORE together with
    UNIQUE(notice_id, resident_id) makes this safe to call again: a retry
    only fills in residents who are still missing an alert and never
    creates a duplicate. Returns the number of new alerts created.
    """
    cur = db.execute(
        """
        INSERT OR IGNORE INTO alerts (notice_id, resident_id)
        SELECT n.id, s.resident_id
        FROM notices n
        JOIN subscriptions s ON s.district_id = n.district_id
        WHERE n.id = ?
        """,
        (notice_id,),
    )
    db.commit()
    return cur.rowcount


def publish_notice(db, *, district_id, title, body, severity, notice_date, admin_id):
    """Save a notice and deliver it in the same request. Returns (notice_id, delivered)."""
    cur = db.execute(
        """
        INSERT INTO notices (district_id, title, body, severity, notice_date, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (district_id, title, body, severity, notice_date, admin_id),
    )
    notice_id = cur.lastrowid
    db.commit()
    return notice_id, deliver_notice(db, notice_id)


def inbox(db, resident_id):
    return db.execute(
        """
        SELECT a.id AS alert_id, a.delivered_at, a.read_at,
               n.id AS notice_id, n.title, n.body, n.severity, n.notice_date,
               d.name AS district, d.state
        FROM alerts a
        JOIN notices n ON n.id = a.notice_id
        JOIN districts d ON d.id = n.district_id
        WHERE a.resident_id = ?
        ORDER BY n.notice_date DESC, a.delivered_at DESC
        """,
        (resident_id,),
    ).fetchall()


def mark_read(db, resident_id, alert_id):
    db.execute(
        """
        UPDATE alerts SET read_at = datetime('now')
        WHERE id = ? AND resident_id = ? AND read_at IS NULL
        """,
        (alert_id, resident_id),
    )
    db.commit()


def notice_summaries(db):
    """Every notice with its delivery and read counts, newest first."""
    return db.execute(
        """
        SELECT n.id, n.title, n.severity, n.notice_date, n.created_at,
               d.name AS district, d.state,
               COUNT(a.id) AS delivered,
               COUNT(a.read_at) AS read_count
        FROM notices n
        JOIN districts d ON d.id = n.district_id
        LEFT JOIN alerts a ON a.notice_id = n.id
        GROUP BY n.id
        ORDER BY n.notice_date DESC, n.id DESC
        """
    ).fetchall()


def delivery_history(db, notice_id):
    """Who received a notice, when, and whether they have read it."""
    return db.execute(
        """
        SELECT r.name, r.email, a.delivered_at, a.read_at
        FROM alerts a
        JOIN residents r ON r.id = a.resident_id
        WHERE a.notice_id = ?
        ORDER BY a.delivered_at, r.name
        """,
        (notice_id,),
    ).fetchall()


def pending_count(db, notice_id):
    """Current subscribers of the notice's district who have no alert yet."""
    return db.execute(
        """
        SELECT COUNT(*)
        FROM notices n
        JOIN subscriptions s ON s.district_id = n.district_id
        LEFT JOIN alerts a ON a.notice_id = n.id AND a.resident_id = s.resident_id
        WHERE n.id = ? AND a.id IS NULL
        """,
        (notice_id,),
    ).fetchone()[0]
