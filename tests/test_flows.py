"""End-to-end flows through the web app."""


def register(browser, name, email):
    return browser.post("/auth/register", {"name": name, "email": email, "password": "password123"})


def test_full_flow_subscribe_publish_inbox_history(app, db, make_browser):
    resident = make_browser()
    register(resident, "Asha", "asha@example.com")
    dhanbad = db.execute("SELECT id FROM districts WHERE name = 'Dhanbad'").fetchone()[0]
    resident.post("/me/districts", {"district_id": str(dhanbad)})

    admin = make_browser()
    page = admin.post("/auth/admin", {"username": "officer", "password": "admin-pass-123"})
    assert b"Published notices" in page.data

    page = admin.post("/admin/notices/new", {
        "district_id": str(dhanbad), "severity": "emergency", "notice_date": "2026-12-07",
        "title": "Cholera outbreak near Jharia", "body": "Boil drinking water.",
    })
    assert b"published to 1 subscriber" in page.data
    assert b"asha@example.com" in page.data  # delivery history

    inbox = resident.get("/me/inbox")
    assert b"Cholera outbreak near Jharia" in inbox.data

    # Retrying from the admin page creates nothing new.
    notice_id = db.execute("SELECT id FROM notices").fetchone()[0]
    page = admin.post(f"/admin/notices/{notice_id}/retry")
    assert b"No duplicates were created" in page.data
    assert db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 1


def test_pages_require_the_right_login(browser):
    assert browser.get("/admin/").status_code == 302
    assert browser.get("/me/inbox").status_code == 302


def test_post_without_csrf_token_is_rejected(app):
    client = app.test_client()
    res = client.post("/auth/login", data={"email": "a@b.c", "password": "x"})
    assert res.status_code == 400


def test_invalid_notice_is_not_published(db, make_browser):
    admin = make_browser()
    admin.post("/auth/admin", {"username": "officer", "password": "admin-pass-123"})
    page = admin.post("/admin/notices/new", {"district_id": "", "severity": "warning",
                                             "notice_date": "2026-12-07", "title": "x", "body": "y"})
    assert b"Choose the affected district" in page.data
    assert db.execute("SELECT COUNT(*) FROM notices").fetchone()[0] == 0


def test_login_redirect_rejects_external_urls(make_browser):
    b = make_browser()
    register(b, "Asha", "asha@example.com")
    b.post("/auth/logout")
    res = b.post("/auth/login?next=//evil.example.com",
                 {"email": "asha@example.com", "password": "password123"}, follow_redirects=False)
    assert res.headers["Location"].endswith("/me/inbox")
