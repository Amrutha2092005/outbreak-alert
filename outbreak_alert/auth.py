import functools
import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.before_app_request
def load_user():
    g.resident = g.admin = None
    db = get_db()
    if rid := session.get("resident_id"):
        g.resident = db.execute("SELECT id, name, email FROM residents WHERE id = ?", (rid,)).fetchone()
    if aid := session.get("admin_id"):
        g.admin = db.execute("SELECT id, username FROM admins WHERE id = ?", (aid,)).fetchone()


def resident_required(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.resident is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped


def admin_required(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.admin is None:
            return redirect(url_for("auth.admin_login"))
        return view(**kwargs)
    return wrapped


def _start_session(**ids):
    token = session.get("csrf_token")
    session.clear()
    session.update(ids)
    if token:
        session["csrf_token"] = token


@bp.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        error = None
        if not name or not email:
            error = "Enter your name and email."
        elif len(password) < 8:
            error = "Use a password of at least 8 characters."
        if error is None:
            db = get_db()
            try:
                cur = db.execute(
                    "INSERT INTO residents (name, email, password_hash) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password)),
                )
                db.commit()
            except sqlite3.IntegrityError:
                error = "An account with that email already exists. Log in instead."
            else:
                _start_session(resident_id=cur.lastrowid)
                flash("Account created. Choose the districts you want notices for.")
                return redirect(url_for("resident.districts"))
        flash(error, "error")
    return render_template("auth/register.html")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        row = get_db().execute(
            "SELECT id, password_hash FROM residents WHERE email = ?", (email,)
        ).fetchone()
        if row and check_password_hash(row["password_hash"], request.form["password"]):
            _start_session(resident_id=row["id"])
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("resident.inbox"))
        flash("That email and password don't match an account.", "error")
    return render_template("auth/login.html")


@bp.route("/admin", methods=("GET", "POST"))
def admin_login():
    if request.method == "POST":
        row = get_db().execute(
            "SELECT id, password_hash FROM admins WHERE username = ?",
            (request.form["username"].strip(),),
        ).fetchone()
        if row and check_password_hash(row["password_hash"], request.form["password"]):
            _start_session(admin_id=row["id"])
            return redirect(url_for("admin.dashboard"))
        flash("That username and password don't match an administrator.", "error")
    return render_template("auth/admin_login.html")


@bp.route("/logout", methods=("POST",))
def logout():
    _start_session()
    return redirect(url_for("index"))
