import re

import pytest

from outbreak_alert import create_app
from outbreak_alert.db import create_admin, get_db, init_db


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite")})
    with app.app_context():
        init_db()
        create_admin("officer", "admin-pass-123")
    return app


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


class Browser:
    """A test client that copies the CSRF token from each page into its forms."""

    def __init__(self, client):
        self.client = client

    def get(self, url, **kw):
        return self.client.get(url, **kw)

    def post(self, url, data=None, follow_redirects=True):
        page = self.client.get("/auth/login").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', page)
        data = dict(data or {})
        if token:
            data["csrf_token"] = token.group(1)
        return self.client.post(url, data=data, follow_redirects=follow_redirects)


@pytest.fixture
def browser(app):
    return Browser(app.test_client())


@pytest.fixture
def make_browser(app):
    return lambda: Browser(app.test_client())
