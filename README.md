# OutbreakAlert: Local Health Notifications

A Flask + SQLite web app where residents subscribe to their district and health administrators publish dated outbreak notices for an affected area. Each notice is delivered to the inbox of every resident subscribed to that district.

![Resident inbox](docs/resident-inbox.png)

## Features

**For residents**
- Create an account and subscribe to one or more districts.
- An inbox of notices for their districts, newest first, with severity (advisory, warning, emergency) and the date the notice applies from. Unread notices are marked and can be marked as read.

**For administrators**
- Publish a dated notice for a district. It is matched to subscribers by `district_id` and delivered immediately.
- See every notice with delivered and read counts, and subscriber counts per district.
- Open a notice to review its delivery history: who received it, when, and whether they've read it.
- Retry delivery safely (see below).

![Delivery history](docs/delivery-history.png)

## How duplicate-free delivery works

The `alerts` table stores exactly one row per notice and subscriber:

```sql
CREATE TABLE alerts (
    id            INTEGER PRIMARY KEY,
    notice_id     INTEGER NOT NULL REFERENCES notices(id),
    resident_id   INTEGER NOT NULL REFERENCES residents(id),
    delivered_at  TEXT NOT NULL DEFAULT (datetime('now')),
    read_at       TEXT,
    UNIQUE (notice_id, resident_id)
);
```

Delivery is a single set-based insert that matches subscribers by district ID:

```sql
INSERT OR IGNORE INTO alerts (notice_id, resident_id)
SELECT n.id, s.resident_id
FROM notices n
JOIN subscriptions s ON s.district_id = n.district_id
WHERE n.id = ?;
```

Because of the `UNIQUE` constraint and `INSERT OR IGNORE`, running delivery again (a retry after a crash, a double click, a re-sent request) only fills in subscribers who are still missing the alert and can never create a duplicate. This is covered by tests in `tests/test_alerts.py`.

## Tech stack

Python 3.10+, Flask 3, SQLite (via the standard library `sqlite3` module), Jinja templates, plain CSS, pytest.

## Running locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

flask --app outbreak_alert init-db        # create tables and sample districts
flask --app outbreak_alert seed-demo      # optional: demo residents, admin and notices
flask --app outbreak_alert run --debug    # http://127.0.0.1:5000
```

With demo data: administrator login is `admin` / `admin12345` (at `/auth/admin`), and residents such as `asha@example.com` use `password123`.

To create your own administrator:

```bash
flask --app outbreak_alert create-admin yourname
```

Set a real `SECRET_KEY` environment variable before deploying anywhere public.

## Tests

```bash
python -m pytest
```

The tests cover district matching, idempotent retries, the database-level duplicate guard, read tracking, access control, CSRF protection, and a full subscribe → publish → inbox → delivery history flow.

## Project structure

```
outbreak_alert/
  __init__.py     app factory and CSRF check
  schema.sql      tables, constraints and indexes
  db.py           connection handling and CLI commands
  alerts.py       matching, delivery, inbox and history queries
  auth.py         resident and administrator login
  resident.py     inbox and district subscriptions
  admin.py        publishing, dashboard, delivery history, retry
  templates/      Jinja pages
  static/         stylesheet
tests/            pytest suite
```
