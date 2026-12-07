import sqlite3

import click
from flask import current_app, g
from werkzeug.security import generate_password_hash

SAMPLE_DISTRICTS = [
    ("Dhanbad", "Jharkhand"), ("Ranchi", "Jharkhand"), ("Bokaro", "Jharkhand"),
    ("Hyderabad", "Telangana"), ("Bhadradri Kothagudem", "Telangana"),
    ("Peddapalli", "Telangana"), ("Mancherial", "Telangana"),
]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))
    db.executemany(
        "INSERT OR IGNORE INTO districts (name, state) VALUES (?, ?)", SAMPLE_DISTRICTS
    )
    db.commit()


def create_admin(username, password):
    db = get_db()
    db.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        (username, generate_password_hash(password)),
    )
    db.commit()


@click.command("init-db")
def init_db_command():
    """Create the tables and load sample districts."""
    init_db()
    click.echo("Database ready.")


@click.command("create-admin")
@click.argument("username")
@click.password_option()
def create_admin_command(username, password):
    """Create an administrator account."""
    try:
        create_admin(username, password)
    except sqlite3.IntegrityError:
        raise click.ClickException(f"An admin called {username} already exists.")
    click.echo(f"Admin {username} created.")


@click.command("seed-demo")
def seed_demo_command():
    """Add demo residents (password: password123), an admin (admin / admin12345) and notices."""
    from . import alerts

    db = get_db()
    if db.execute("SELECT 1 FROM residents LIMIT 1").fetchone():
        raise click.ClickException("The database already has residents. Run this on a fresh database.")
    create_admin("admin", "admin12345")
    people = [
        ("Asha Kumari", "asha@example.com", ["Dhanbad"]),
        ("Ravi Teja", "ravi@example.com", ["Dhanbad", "Bokaro"]),
        ("Meena Reddy", "meena@example.com", ["Hyderabad"]),
        ("Suresh Naik", "suresh@example.com", ["Bhadradri Kothagudem", "Hyderabad"]),
    ]
    pw = generate_password_hash("password123")
    for name, email, districts in people:
        rid = db.execute(
            "INSERT INTO residents (name, email, password_hash) VALUES (?, ?, ?)", (name, email, pw)
        ).lastrowid
        for d in districts:
            db.execute(
                "INSERT INTO subscriptions (resident_id, district_id) SELECT ?, id FROM districts WHERE name = ?",
                (rid, d),
            )
    db.commit()
    district = lambda name: db.execute("SELECT id FROM districts WHERE name = ?", (name,)).fetchone()[0]
    for d, sev, day, title, body in [
        ("Dhanbad", "warning", "2026-12-02", "Dengue cases rising in Jharia and Sindri",
         "Clear standing water around your home and use mosquito nets at night. Free testing at Sadar Hospital."),
        ("Hyderabad", "advisory", "2026-12-04", "Seasonal flu vaccination camp",
         "Free flu shots at all urban primary health centres this week, 9 am to 4 pm."),
        ("Dhanbad", "emergency", "2026-12-06", "Contaminated water supply in ward 12",
         "Do not drink tap water in ward 12 until further notice. Boil all water. Tankers will visit twice a day."),
    ]:
        alerts.publish_notice(db, district_id=district(d), title=title, body=body,
                              severity=sev, notice_date=day, admin_id=1)
    click.echo("Demo data added. Admin login: admin / admin12345. Residents: password123.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
    app.cli.add_command(seed_demo_command)
