from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from . import alerts
from .auth import resident_required
from .db import get_db

bp = Blueprint("resident", __name__, url_prefix="/me")


def home():
    if g.admin:
        return redirect(url_for("admin.dashboard"))
    if g.resident:
        return redirect(url_for("resident.inbox"))
    return render_template("home.html")


@bp.route("/inbox")
@resident_required
def inbox():
    db = get_db()
    items = alerts.inbox(db, g.resident["id"])
    has_subs = db.execute(
        "SELECT 1 FROM subscriptions WHERE resident_id = ? LIMIT 1", (g.resident["id"],)
    ).fetchone()
    return render_template("resident/inbox.html", items=items, has_subs=has_subs)


@bp.route("/inbox/<int:alert_id>/read", methods=("POST",))
@resident_required
def mark_read(alert_id):
    alerts.mark_read(get_db(), g.resident["id"], alert_id)
    return redirect(url_for("resident.inbox"))


@bp.route("/districts", methods=("GET", "POST"))
@resident_required
def districts():
    db = get_db()
    rid = g.resident["id"]
    if request.method == "POST":
        chosen = {int(x) for x in request.form.getlist("district_id") if x.isdigit()}
        db.execute("DELETE FROM subscriptions WHERE resident_id = ?", (rid,))
        db.executemany(
            "INSERT INTO subscriptions (resident_id, district_id) "
            "SELECT ?, id FROM districts WHERE id = ?",
            [(rid, d) for d in chosen],
        )
        db.commit()
        flash("Districts saved. New notices for them will appear in your inbox.")
        return redirect(url_for("resident.inbox"))

    rows = db.execute(
        """
        SELECT d.id, d.name, d.state, s.resident_id IS NOT NULL AS subscribed
        FROM districts d
        LEFT JOIN subscriptions s ON s.district_id = d.id AND s.resident_id = ?
        ORDER BY d.state, d.name
        """,
        (rid,),
    ).fetchall()
    return render_template("resident/districts.html", districts=rows)
