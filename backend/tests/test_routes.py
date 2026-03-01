"""
test_routes.py — Route / Integration Layer Tests

Tests call the HTTP endpoints end-to-end via the Flask test client.
They verify that:
  - Authentication is enforced on every protected route.
  - Service exceptions are mapped to the correct HTTP status codes.
  - Request/response serialisation works correctly.

Naming convention: test_<subject>_<condition>
"""

from __future__ import annotations

import pytest
from flask.testing import FlaskClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _create_user(client: FlaskClient, name: str, role: str, pin: str) -> tuple[dict, str]:
    """POST /api/users/ and return (user dict, token)."""
    res = client.post("/api/users/", json={"name": name, "role": role, "pin": pin})
    assert res.status_code == 201, res.get_json()
    data = res.get_json()
    return data["user"], data["token"]


def _login(client: FlaskClient, user_id: int, pin: str) -> str:
    """POST /api/users/login and return the Bearer token string."""
    res = client.post("/api/users/login", json={"user_id": user_id, "pin": pin})
    assert res.status_code == 200, res.get_json()
    return res.get_json()["token"]


def _auth(token: str) -> dict:
    """Return headers dict with Bearer token."""
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


class TestAuthentication:
    def test_login_returns_token_and_user(self, client: FlaskClient) -> None:
        user, token = _create_user(client, "Alice", "EMPLOYEE", "1234")
        # Re-login to verify the endpoint independently
        res = client.post("/api/users/login", json={"user_id": user["id"], "pin": "1234"})

        assert res.status_code == 200
        data = res.get_json()
        assert "token" in data
        assert data["user"]["id"] == user["id"]
        assert data["user"]["name"] == "Alice"
        # Ensure pin_hash is never leaked in the response
        assert "pin_hash" not in data["user"]

    def test_login_wrong_pin_returns_403(self, client: FlaskClient) -> None:
        user, _ = _create_user(client, "Bob", "EMPLOYEE", "1234")
        res = client.post("/api/users/login", json={"user_id": user["id"], "pin": "9999"})
        assert res.status_code == 403

    def test_login_unknown_user_returns_404(self, client: FlaskClient) -> None:
        res = client.post("/api/users/login", json={"user_id": 9999, "pin": "1234"})
        assert res.status_code == 404

    def test_protected_expense_route_without_token_returns_401(
        self, client: FlaskClient
    ) -> None:
        res = client.get("/api/expenses/")
        assert res.status_code == 401
        assert "error" in res.get_json()

    def test_protected_expense_route_with_invalid_token_returns_401(
        self, client: FlaskClient
    ) -> None:
        res = client.get("/api/expenses/", headers={"Authorization": "Bearer bogus"})
        assert res.status_code == 401

    def test_create_expense_without_token_returns_401(self, client: FlaskClient) -> None:
        res = client.post("/api/expenses/", json={"title": "Lunch", "amount": 10.0})
        assert res.status_code == 401


# ---------------------------------------------------------------------------
# User creation
# ---------------------------------------------------------------------------


class TestUserRoutes:
    def test_create_user_returns_201(self, client: FlaskClient) -> None:
        res = client.post("/api/users/", json={"name": "Eve", "role": "MANAGER", "pin": "5678"})
        assert res.status_code == 201
        data = res.get_json()
        # Response is now {token, user}
        assert data["user"]["name"] == "Eve"
        assert data["user"]["role"] == "MANAGER"
        assert "token" in data
        assert "pin_hash" not in data["user"]

    def test_create_user_blank_name_returns_400(self, client: FlaskClient) -> None:
        res = client.post("/api/users/", json={"name": "   ", "role": "EMPLOYEE", "pin": "1234"})
        assert res.status_code == 400

    def test_create_user_invalid_pin_returns_400(self, client: FlaskClient) -> None:
        res = client.post("/api/users/", json={"name": "Eve", "role": "EMPLOYEE", "pin": "abc"})
        assert res.status_code == 400

    def test_list_users_returns_200(self, client: FlaskClient) -> None:
        _create_user(client, "A", "EMPLOYEE", "1111")
        _create_user(client, "B", "MANAGER", "2222")
        res = client.get("/api/users/")
        assert res.status_code == 200
        assert len(res.get_json()) == 2


# ---------------------------------------------------------------------------
# Expense CRUD — authenticated
# ---------------------------------------------------------------------------


class TestExpenseRoutes:
    def test_create_expense_happy_path(self, client: FlaskClient) -> None:
        user, token = _create_user(client, "Alice", "EMPLOYEE", "1234")

        res = client.post(
            "/api/expenses/",
            json={"title": "Team Lunch", "amount": 45.00},
            headers=_auth(token),
        )
        assert res.status_code == 201
        data = res.get_json()
        assert data["title"] == "Team Lunch"
        assert data["status"] == "DRAFT"
        assert data["user_id"] == user["id"]

    def test_create_expense_negative_amount_returns_400(self, client: FlaskClient) -> None:
        _, token = _create_user(client, "Alice", "EMPLOYEE", "1234")

        res = client.post(
            "/api/expenses/",
            json={"title": "Bad", "amount": -5.00},
            headers=_auth(token),
        )
        assert res.status_code == 400

    def test_employee_list_sees_only_own_expenses(self, client: FlaskClient) -> None:
        emp1, t1 = _create_user(client, "Alice", "EMPLOYEE", "1234")
        emp2, t2 = _create_user(client, "Carol", "EMPLOYEE", "5678")

        client.post("/api/expenses/", json={"title": "A", "amount": 10}, headers=_auth(t1))
        client.post("/api/expenses/", json={"title": "B", "amount": 20}, headers=_auth(t2))

        res = client.get("/api/expenses/", headers=_auth(t1))
        assert res.status_code == 200
        expenses = res.get_json()
        assert len(expenses) == 1
        assert expenses[0]["title"] == "A"

    def test_manager_list_excludes_drafts(self, client: FlaskClient) -> None:
        _, t_emp = _create_user(client, "Alice", "EMPLOYEE", "1234")
        _, t_mgr = _create_user(client, "Bob", "MANAGER", "5678")

        # Create a draft (should be hidden from manager)
        res = client.post(
            "/api/expenses/", json={"title": "Draft", "amount": 10}, headers=_auth(t_emp)
        )
        exp_id = res.get_json()["id"]

        # Submit it (should now be visible to manager)
        client.post(f"/api/expenses/{exp_id}/submit", headers=_auth(t_emp))

        res = client.get("/api/expenses/", headers=_auth(t_mgr))
        assert res.status_code == 200
        expenses = res.get_json()
        assert len(expenses) == 1
        assert expenses[0]["status"] == "SUBMITTED"

    def test_submit_expense_by_owner(self, client: FlaskClient) -> None:
        _, token = _create_user(client, "Alice", "EMPLOYEE", "1234")

        res = client.post("/api/expenses/", json={"title": "Flight", "amount": 500}, headers=_auth(token))
        exp_id = res.get_json()["id"]

        res = client.post(f"/api/expenses/{exp_id}/submit", headers=_auth(token))
        assert res.status_code == 200
        assert res.get_json()["status"] == "SUBMITTED"

    def test_submit_expense_by_non_owner_returns_403(self, client: FlaskClient) -> None:
        _, t_owner = _create_user(client, "Alice", "EMPLOYEE", "1234")
        _, t_other = _create_user(client, "Carol", "EMPLOYEE", "5678")

        res = client.post("/api/expenses/", json={"title": "X", "amount": 10}, headers=_auth(t_owner))
        exp_id = res.get_json()["id"]

        res = client.post(f"/api/expenses/{exp_id}/submit", headers=_auth(t_other))
        assert res.status_code == 403

    def test_delete_draft_by_owner(self, client: FlaskClient) -> None:
        _, token = _create_user(client, "Alice", "EMPLOYEE", "1234")

        res = client.post("/api/expenses/", json={"title": "Misc", "amount": 5}, headers=_auth(token))
        exp_id = res.get_json()["id"]

        res = client.delete(f"/api/expenses/{exp_id}", headers=_auth(token))
        assert res.status_code == 200

        res = client.get(f"/api/expenses/{exp_id}", headers=_auth(token))
        assert res.status_code == 404


# ---------------------------------------------------------------------------
# Manager approve / reject — role enforcement
# ---------------------------------------------------------------------------


class TestManagerActions:
    def _setup(self, client: FlaskClient) -> tuple[dict, dict, str, str, int]:
        """Create employee + manager, create and submit an expense. Return tokens + expense_id."""
        _, t_emp = _create_user(client, "Alice", "EMPLOYEE", "1234")
        _, t_mgr = _create_user(client, "Bob", "MANAGER", "5678")

        res = client.post("/api/expenses/", json={"title": "Hotel", "amount": 300}, headers=_auth(t_emp))
        exp_id = res.get_json()["id"]
        client.post(f"/api/expenses/{exp_id}/submit", headers=_auth(t_emp))

        return {}, {}, t_emp, t_mgr, exp_id

    def test_manager_can_approve(self, client: FlaskClient) -> None:
        _, _, _, t_mgr, exp_id = self._setup(client)
        res = client.post(f"/api/expenses/{exp_id}/approve", headers=_auth(t_mgr))
        assert res.status_code == 200
        assert res.get_json()["status"] == "APPROVED"

    def test_employee_cannot_approve_returns_403(self, client: FlaskClient) -> None:
        _, _, t_emp, _, exp_id = self._setup(client)
        res = client.post(f"/api/expenses/{exp_id}/approve", headers=_auth(t_emp))
        assert res.status_code == 403

    def test_manager_can_reject(self, client: FlaskClient) -> None:
        _, _, _, t_mgr, exp_id = self._setup(client)
        res = client.post(f"/api/expenses/{exp_id}/reject", headers=_auth(t_mgr))
        assert res.status_code == 200
        assert res.get_json()["status"] == "REJECTED"

    def test_approve_without_token_returns_401(self, client: FlaskClient) -> None:
        _, _, _, _, exp_id = self._setup(client)
        res = client.post(f"/api/expenses/{exp_id}/approve")
        assert res.status_code == 401
