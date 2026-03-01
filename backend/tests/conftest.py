"""
conftest.py — Pytest fixtures

Provides an isolated Flask application and service context backed by an
in-memory SQLite database. Every test function gets a freshly created and
torn-down database — tests are completely independent.

See AGENTS.md §6 for testing rules.
"""

from __future__ import annotations

from collections.abc import Generator

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from models import User, UserRole, db as _db


# ---------------------------------------------------------------------------
# Application & DB fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def app() -> Flask:
    """
    Spin up a Flask application backed by an in-memory SQLite database.
    Scope is 'function' so each test starts with a clean slate.
    """
    flask_app = create_app(
        test_config={
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        }
    )
    return flask_app


@pytest.fixture(scope="function")
def db(app: Flask):
    """
    Yield the SQLAlchemy db object bound to the test app context.
    Tables are created before the test and dropped after.
    """
    with app.app_context():
        _db.create_all()
        yield _db
        _db.session.remove()
        _db.drop_all()


@pytest.fixture(scope="function")
def client(app: Flask) -> Generator[FlaskClient, None, None]:
    """HTTP test client for integration-style route tests."""
    with app.app_context():
        _db.create_all()
        yield app.test_client()
        _db.session.remove()
        _db.drop_all()


# ---------------------------------------------------------------------------
# Convenience user fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def employee(db) -> User:
    """A persisted EMPLOYEE user."""
    from services import UserService
    return UserService.create_user(name="Alice Employee", role=UserRole.EMPLOYEE, pin="1234")


@pytest.fixture()
def manager(db) -> User:
    """A persisted MANAGER user."""
    from services import UserService
    return UserService.create_user(name="Bob Manager", role=UserRole.MANAGER, pin="5678")
