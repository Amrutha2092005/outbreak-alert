import os
import secrets

from flask import Flask, abort, request, session


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "outbreak_alert.sqlite"),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    from . import db, auth, resident, admin
    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(resident.bp)
    app.register_blueprint(admin.bp)
    app.add_url_rule("/", endpoint="index", view_func=resident.home)

    # Simple CSRF protection: every POST form must echo the token stored in the session.
    @app.before_request
    def check_csrf():
        if request.method == "POST":
            token = session.get("csrf_token")
            if not token or request.form.get("csrf_token") != token:
                abort(400, "Form expired. Go back, refresh the page and try again.")

    @app.context_processor
    def inject_csrf():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        return {"csrf_token": session["csrf_token"]}

    return app
