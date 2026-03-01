"""
routes.py — Transport Layer (Flask Blueprints)

Rules (from AGENTS.md §2):
  - Parse HTTP input and call a Service method. That is all.
  - NEVER query the database directly.
  - NEVER contain if/else business logic (role checks, state machine transitions).
  - Map service exceptions to HTTP status codes using the contract in AGENTS.md §5.
"""

from __future__ import annotations

from flask import Blueprint, Response, abort, current_app, jsonify, request
from itsdangerous import BadSignature, URLSafeSerializer
from pydantic import ValidationError

from schemas import (
    ExpenseCreate,
    ExpenseResponse,
    ExpenseUpdate,
    LoginRequest,
    LoginResponse,
    UserCreate,
    UserResponse,
)
from services import ExpenseService, UserService

users_bp = Blueprint("users", __name__, url_prefix="/api/users")
expenses_bp = Blueprint("expenses", __name__, url_prefix="/api/expenses")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _error(message: str, status: int) -> tuple[Response, int]:
    """Return a standardised error envelope."""
    return jsonify({"error": message}), status


def _generate_token(user_id: int) -> str:
    """Create a signed token encoding the user_id."""
    s: URLSafeSerializer = URLSafeSerializer(current_app.config["SECRET_KEY"])
    return s.dumps({"user_id": user_id})


def _require_auth() -> int:
    """
    Decode the Bearer token from the Authorization header.
    Returns the authenticated user_id, or aborts with HTTP 401.
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        abort(401, description="Authentication required — include Authorization: Bearer <token>")
    token = auth_header.removeprefix("Bearer ")
    try:
        s: URLSafeSerializer = URLSafeSerializer(current_app.config["SECRET_KEY"])
        payload: dict = s.loads(token)
        return int(payload["user_id"])
    except (BadSignature, KeyError, ValueError):
        abort(401, description="Invalid or expired token")


# ---------------------------------------------------------------------------
# User routes
# ---------------------------------------------------------------------------


@users_bp.post("/")
def create_user() -> tuple[Response, int]:
    try:
        payload = UserCreate.model_validate(request.get_json(force=True) or {})
    except ValidationError as exc:
        return _error(exc.errors()[0]["msg"], 400)

    user = UserService.create_user(name=payload.name, role=payload.role, pin=payload.pin)
    token = _generate_token(user.id)
    response = LoginResponse(token=token, user=UserResponse.model_validate(user))
    return jsonify(response.model_dump()), 201


@users_bp.post("/login")
def login_user() -> tuple[Response, int]:
    try:
        payload = LoginRequest.model_validate(request.get_json(force=True) or {})
    except ValidationError as exc:
        return _error(exc.errors()[0]["msg"], 400)

    try:
        user = UserService.authenticate_user(user_id=payload.user_id, pin=payload.pin)
    except LookupError as exc:
        return _error(str(exc), 404)
    except PermissionError as exc:
        return _error(str(exc), 403)

    token = _generate_token(user.id)
    response = LoginResponse(token=token, user=UserResponse.model_validate(user))
    return jsonify(response.model_dump()), 200


@users_bp.get("/")
def list_users() -> tuple[Response, int]:
    users = UserService.list_users()
    return jsonify([UserResponse.model_validate(u).model_dump() for u in users]), 200


@users_bp.get("/<int:user_id>")
def get_user(user_id: int) -> tuple[Response, int]:
    try:
        user = UserService.get_user(user_id)
    except LookupError as exc:
        return _error(str(exc), 404)
    return jsonify(UserResponse.model_validate(user).model_dump()), 200


# ---------------------------------------------------------------------------
# Expense routes
# ---------------------------------------------------------------------------


@expenses_bp.post("/")
def create_expense() -> tuple[Response, int]:
    user_id: int = _require_auth()

    try:
        payload = ExpenseCreate.model_validate(request.get_json(force=True) or {})
    except ValidationError as exc:
        return _error(exc.errors()[0]["msg"], 400)

    try:
        expense = ExpenseService.create_expense(user_id=user_id, data=payload)
    except LookupError as exc:
        return _error(str(exc), 404)
    except ValueError as exc:
        return _error(str(exc), 400)

    return jsonify(ExpenseResponse.model_validate(expense).model_dump(mode="json")), 201


@expenses_bp.get("/")
def list_expenses() -> tuple[Response, int]:
    user_id: int = _require_auth()
    expenses = ExpenseService.list_expenses_for_user(user_id)
    return (
        jsonify([ExpenseResponse.model_validate(e).model_dump(mode="json") for e in expenses]),
        200,
    )


@expenses_bp.get("/<int:expense_id>")
def get_expense(expense_id: int) -> tuple[Response, int]:
    try:
        expense = ExpenseService.get_expense(expense_id)
    except LookupError as exc:
        return _error(str(exc), 404)
    return jsonify(ExpenseResponse.model_validate(expense).model_dump(mode="json")), 200


@expenses_bp.patch("/<int:expense_id>")
def update_expense(expense_id: int) -> tuple[Response, int]:
    user_id: int = _require_auth()

    try:
        payload = ExpenseUpdate.model_validate(request.get_json(force=True) or {})
    except ValidationError as exc:
        return _error(exc.errors()[0]["msg"], 400)

    try:
        expense = ExpenseService.update_expense(
            expense_id=expense_id, user_id=user_id, data=payload
        )
    except LookupError as exc:
        return _error(str(exc), 404)
    except PermissionError as exc:
        return _error(str(exc), 403)
    except ValueError as exc:
        return _error(str(exc), 400)

    return jsonify(ExpenseResponse.model_validate(expense).model_dump(mode="json")), 200


@expenses_bp.post("/<int:expense_id>/submit")
def submit_expense(expense_id: int) -> tuple[Response, int]:
    user_id: int = _require_auth()

    try:
        expense = ExpenseService.submit_expense(
            expense_id=expense_id, user_id=user_id
        )
    except LookupError as exc:
        return _error(str(exc), 404)
    except PermissionError as exc:
        return _error(str(exc), 403)
    except ValueError as exc:
        return _error(str(exc), 400)

    return jsonify(ExpenseResponse.model_validate(expense).model_dump(mode="json")), 200


@expenses_bp.post("/<int:expense_id>/approve")
def approve_expense(expense_id: int) -> tuple[Response, int]:
    approver_id: int = _require_auth()

    try:
        expense = ExpenseService.approve_expense(
            expense_id=expense_id, approver_id=approver_id
        )
    except LookupError as exc:
        return _error(str(exc), 404)
    except PermissionError as exc:
        return _error(str(exc), 403)
    except ValueError as exc:
        return _error(str(exc), 400)

    return jsonify(ExpenseResponse.model_validate(expense).model_dump(mode="json")), 200


@expenses_bp.post("/<int:expense_id>/reject")
def reject_expense(expense_id: int) -> tuple[Response, int]:
    approver_id: int = _require_auth()

    try:
        expense = ExpenseService.reject_expense(
            expense_id=expense_id, approver_id=approver_id
        )
    except LookupError as exc:
        return _error(str(exc), 404)
    except PermissionError as exc:
        return _error(str(exc), 403)
    except ValueError as exc:
        return _error(str(exc), 400)

    return jsonify(ExpenseResponse.model_validate(expense).model_dump(mode="json")), 200


@expenses_bp.delete("/<int:expense_id>")
def delete_expense(expense_id: int) -> tuple[Response, int]:
    user_id: int = _require_auth()

    try:
        ExpenseService.delete_expense(expense_id=expense_id, user_id=user_id)
    except LookupError as exc:
        return _error(str(exc), 404)
    except PermissionError as exc:
        return _error(str(exc), 403)
    except ValueError as exc:
        return _error(str(exc), 400)

    return jsonify({"message": f"Expense id={expense_id} deleted"}), 200
