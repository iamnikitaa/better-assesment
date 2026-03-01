"""
app.py — Application Factory

Creates and configures the Flask application.
Uses the factory pattern so tests can spin up isolated instances.
"""

from __future__ import annotations

import logging
from typing import Optional

from flask import Flask, Response, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from models import db


def create_app(test_config: Optional[dict] = None) -> Flask:
    """
    Application factory.

    Parameters
    ----------
    test_config:
        Optional dictionary of configuration overrides. Used by the test
        suite to inject an in-memory SQLite database without touching the
        real database file.
    """
    app = Flask(__name__)

    # ------------------------------------------------------------------
    # Default configuration
    # ------------------------------------------------------------------
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///expenses.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    # Used to sign Bearer tokens. Override with a long random secret in production.
    app.config["SECRET_KEY"] = "change-me-in-production"

    # ------------------------------------------------------------------
    # Test / override configuration
    # ------------------------------------------------------------------
    if test_config is not None:
        app.config.update(test_config)

    # ------------------------------------------------------------------
    # Extensions
    # ------------------------------------------------------------------
    db.init_app(app)
    CORS(app)  # Allow the Vite dev-server to reach the API

    # ------------------------------------------------------------------
    # Structured logging
    # ------------------------------------------------------------------
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # ------------------------------------------------------------------
    # Global error handlers — all errors return JSON  (Observability)
    # ------------------------------------------------------------------
    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException) -> tuple[Response, int]:
        """Convert Werkzeug HTTP exceptions (incl. abort() calls) to JSON."""
        return jsonify({"error": exc.description}), exc.code  # type: ignore[return-value]

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception) -> tuple[Response, int]:
        """Log the full traceback and return a safe 500 JSON body."""
        app.logger.exception("Unhandled exception: %s", exc)
        return jsonify({"error": "An unexpected server error occurred."}), 500

    # ------------------------------------------------------------------
    # Blueprints
    # ------------------------------------------------------------------
    from routes import expenses_bp, users_bp  # noqa: PLC0415 — local import by design

    app.register_blueprint(users_bp)
    app.register_blueprint(expenses_bp)

    # ------------------------------------------------------------------
    # Database bootstrap (create tables if they don't exist)
    # ------------------------------------------------------------------
    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(debug=True, port=5000)
