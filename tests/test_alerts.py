"""Unit tests for matching and idempotent delivery."""
from outbreak_alert import alerts


def add_resident(db, name, *district_names):
    rid = db.execute(
        "INSERT INTO residents (name, email, password_hash) VALUES (?, ?, 'x')",
        (name, f"{name.lower()}@example.com"),
    ).lastrowid
    for d in district_names:
        db.execute(
            "INSERT INTO subscriptions (resident_id, district_id) "
            "SELECT ?, id FROM districts WHERE name = ?",
            (rid, d),
        )
    db.commit()
    return rid


def district_id(db, name):
    return db.execute("SELECT id FROM districts WHERE name = ?", (name,)).fetchone()[0]


def publish(db, district, title="Dengue cases rising"):
    return alerts.publish_notice(
        db, district_id=district_id(db, district), title=title, body="Use mosquito nets.",
        severity="warning", notice_date="2026-12-07", admin_id=1,
    )


def test_notice_reaches_only_subscribers_of_that_district(db):
    asha = add_resident(db, "Asha", "Dhanbad")
    ravi = add_resident(db, "Ravi", "Dhanbad", "Ranchi")
    meena = add_resident(db, "Meena", "Hyderabad")

    notice_id, delivered = publish(db, "Dhanbad")

    assert delivered == 2
    recipients = {r["name"] for r in alerts.delivery_history(db, notice_id)}
    assert recipients == {"Asha", "Ravi"}
    assert alerts.inbox(db, meena) == []
    assert len(alerts.inbox(db, asha)) == 1 and len(alerts.inbox(db, ravi)) == 1


def test_retrying_delivery_never_creates_duplicates(db):
    add_resident(db, "Asha", "Dhanbad")
    notice_id, _ = publish(db, "Dhanbad")

    for _ in range(3):
        assert alerts.deliver_notice(db, notice_id) == 0

    count = db.execute("SELECT COUNT(*) FROM alerts WHERE notice_id = ?", (notice_id,)).fetchone()[0]
    assert count == 1


def test_retry_fills_in_only_missing_subscribers(db):
    add_resident(db, "Asha", "Dhanbad")
    notice_id, delivered = publish(db, "Dhanbad")
    assert delivered == 1

    add_resident(db, "Late Joiner", "Dhanbad")
    assert alerts.pending_count(db, notice_id) == 1
    assert alerts.deliver_notice(db, notice_id) == 1
    assert alerts.pending_count(db, notice_id) == 0
    assert alerts.deliver_notice(db, notice_id) == 0


def test_database_rejects_a_duplicate_alert_directly(db):
    import sqlite3
    import pytest

    rid = add_resident(db, "Asha", "Dhanbad")
    notice_id, _ = publish(db, "Dhanbad")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO alerts (notice_id, resident_id) VALUES (?, ?)", (notice_id, rid))


def test_read_counts_in_summary(db):
    asha = add_resident(db, "Asha", "Dhanbad")
    add_resident(db, "Ravi", "Dhanbad")
    notice_id, _ = publish(db, "Dhanbad")

    alert_id = alerts.inbox(db, asha)[0]["alert_id"]
    alerts.mark_read(db, asha, alert_id)

    summary = next(n for n in alerts.notice_summaries(db) if n["id"] == notice_id)
    assert (summary["delivered"], summary["read_count"]) == (2, 1)


def test_resident_cannot_mark_someone_elses_alert(db):
    asha = add_resident(db, "Asha", "Dhanbad")
    ravi = add_resident(db, "Ravi", "Dhanbad")
    publish(db, "Dhanbad")
    asha_alert = alerts.inbox(db, asha)[0]["alert_id"]

    alerts.mark_read(db, ravi, asha_alert)
    assert alerts.inbox(db, asha)[0]["read_at"] is None
