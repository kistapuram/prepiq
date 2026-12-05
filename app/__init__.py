"""PrepIQ application factory."""
import logging
import os

import click
from flask import Flask, jsonify, render_template, request
from flask_login import current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config

from .extensions import csrf, db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401  (registers tables)
    from .routes import register_blueprints

    register_blueprints(app)
    _register_error_handlers(app)
    _register_template_helpers(app)
    _register_cli(app)
    _register_security_headers(app)

    with app.app_context():
        db.create_all()
        if app.config.get("SEED_ON_START"):
            from .seeds import seed_if_empty

            seed_if_empty()
        from .services.accounts import bootstrap_officer

        bootstrap_officer(app.config["OFFICER_EMAIL"], app.config["OFFICER_PASSWORD"])

    return app


def _register_security_headers(app):
    @app.after_request
    def secure(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=(self)")
        if app.config["SESSION_COOKIE_SECURE"]:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response


def _wants_json() -> bool:
    return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"


def _register_error_handlers(app):
    def render_error(code, title, message):
        if _wants_json():
            return jsonify(ok=False, error=message), code
        return render_template("pages/error.html", code=code, title=title, message=message), code

    @app.errorhandler(400)
    def bad_request(_e):
        return render_error(400, "Bad request", "The request could not be understood.")

    @app.errorhandler(403)
    def forbidden(_e):
        return render_error(403, "Access denied", "You do not have permission to view this.")

    @app.errorhandler(404)
    def not_found(_e):
        return render_error(404, "Page not found", "The page you are looking for does not exist.")

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return render_error(405, "Method not allowed", "That action is not supported here.")

    @app.errorhandler(413)
    def too_large(_e):
        limit = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_error(413, "File too large", f"The file is larger than the {limit} MB limit.")

    @app.errorhandler(429)
    def too_many(_e):
        return render_error(429, "Slow down", "Too many requests. Wait a few minutes and try again.")

    @app.errorhandler(CSRFError)
    def csrf_error(_e):
        return render_error(400, "Session expired", "Your session expired. Refresh the page and try again.")

    @app.errorhandler(SQLAlchemyError)
    def database_error(e):
        db.session.rollback()
        app.logger.exception("Database error: %s", e)
        return render_error(500, "Database error", "We could not save or load your data. Please try again.")

    @app.errorhandler(500)
    def server_error(e):
        app.logger.exception("Server error: %s", e)
        return render_error(500, "Something went wrong", "An unexpected error occurred. Please try again.")

    @login_manager.unauthorized_handler
    def unauthorized():
        from flask import flash, redirect, url_for

        if _wants_json():
            return jsonify(ok=False, error="Please sign in to continue."), 401
        flash(login_manager.login_message, "info")
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))


def _register_template_helpers(app):
    from .services import code_runner, llm
    from .utils.formatting import score_tone, time_ago

    app.jinja_env.filters["time_ago"] = time_ago
    app.jinja_env.filters["tone"] = score_tone

    @app.context_processor
    def inject_globals():
        from .services import accounts

        return {
            "nav_settings": accounts.peek(current_user) if current_user.is_authenticated else None,
            "demo_enabled": app.config["DEMO_ENABLED"],
            "ai_engine_label": llm.engine_label(),
            "llm_enabled": llm.is_enabled(),
            "code_runner_mode": code_runner.mode(),
            "nav_user": current_user if current_user.is_authenticated else None,
        }


def _register_cli(app):
    @app.cli.command("seed")
    def seed_command():
        """Load (or top up) the aptitude, coding and interview question banks."""
        from .seeds import seed_all

        counts = seed_all()
        click.echo(f"Seeded: {counts}")

    @app.cli.command("make-officer")
    @click.argument("email")
    def make_officer_command(email):
        """Give an existing account access to the placement officer dashboard."""
        from .models import User
        from .services.accounts import make_officer

        user = User.query.filter_by(email=email.strip().lower()).first()
        if user is None:
            raise click.ClickException("No account with that email. Register it first.")
        make_officer(user)
        click.echo(f"{user.email} is now a placement officer.")

    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables."""
        db.create_all()
        click.echo("Database initialised.")
