from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import alerts
from .auth import admin_required
from .db import get_db

bp = Blueprint("admin", __name__, url_prefix="/admin")

SEVERITIES = ("advisory", "warning", "emergency")


def _districts(db):
    return db.execute(
        """
        SELECT d.id, d.name, d.state, COUNT(s.resident_id) AS subscribers
        FROM districts d LEFT JOIN subscriptions s ON s.district_id = d.id
        GROUP BY d.id ORDER BY d.state, d.name
        """
    ).fetchall()


@bp.route("/")
@admin_required
def dashboard():
    db = get_db()
    return render_template(
        "admin/dashboard.html",
        notices=alerts.notice_summaries(db),
        districts=_districts(db),
    )


@bp.route("/notices/new", methods=("GET", "POST"))
@admin_required
def new_notice():
    db = get_db()
    form = request.form
    if request.method == "POST":
        error = None
        district = db.execute(
            "SELECT id, name FROM districts WHERE id = ?", (form.get("district_id", type=int),)
        ).fetchone()
        try:
            notice_date = date.fromisoformat(form.get("notice_date", ""))
        except ValueError:
            notice_date = None

        if district is None:
            error = "Choose the affected district."
        elif not form.get("title", "").strip() or not form.get("body", "").strip():
            error = "Give the notice a title and a message."
        elif form.get("severity") not in SEVERITIES:
            error = "Choose a severity."
        elif notice_date is None:
            error = "Enter the date the notice applies from."

        if error is None:
            notice_id, delivered = alerts.publish_notice(
                db,
                district_id=district["id"],
                title=form["title"].strip(),
                body=form["body"].strip(),
                severity=form["severity"],
                notice_date=notice_date.isoformat(),
                admin_id=g.admin["id"],
            )
            flash(f"Notice published to {delivered} subscriber(s) in {district['name']}.")
            return redirect(url_for("admin.notice", notice_id=notice_id))
        flash(error, "error")

    return render_template(
        "admin/new_notice.html",
        districts=_districts(db),
        severities=SEVERITIES,
        today=date.today().isoformat(),
        form=form,
    )


@bp.route("/notices/<int:notice_id>")
@admin_required
def notice(notice_id):
    db = get_db()
    row = db.execute(
        """
        SELECT n.*, d.name AS district, d.state, a.username AS author
        FROM notices n
        JOIN districts d ON d.id = n.district_id
        LEFT JOIN admins a ON a.id = n.created_by
        WHERE n.id = ?
        """,
        (notice_id,),
    ).fetchone()
    if row is None:
        abort(404)
    return render_template(
        "admin/notice.html",
        notice=row,
        history=alerts.delivery_history(db, notice_id),
        pending=alerts.pending_count(db, notice_id),
    )


@bp.route("/notices/<int:notice_id>/retry", methods=("POST",))
@admin_required
def retry(notice_id):
    created = alerts.deliver_notice(get_db(), notice_id)
    flash(
        f"Delivered to {created} more subscriber(s)." if created
        else "Everyone subscribed has already received this notice. No duplicates were created."
    )
    return redirect(url_for("admin.notice", notice_id=notice_id))
