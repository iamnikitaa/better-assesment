"""
test_services.py — Service Layer Unit Tests

Tests call the Service layer directly (no HTTP).
Each test proves a specific domain rule from AGENTS.md §1.

Naming convention: test_<subject>_<condition>
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from models import ExpenseStatus, UserRole
from schemas import ExpenseCreate, ExpenseUpdate, UserCreate
from services import ExpenseService, UserService


# ===========================================================================
# UserService tests
# ===========================================================================


class TestUserService:
    def test_create_user_employee(self, db) -> None:
        user = UserService.create_user(name="Alice", role=UserRole.EMPLOYEE, pin="1234")
        assert user.id is not None
        assert user.name == "Alice"
        assert user.role == UserRole.EMPLOYEE

    def test_create_user_manager(self, db) -> None:
        user = UserService.create_user(name="Bob", role=UserRole.MANAGER, pin="9999")
        assert user.role == UserRole.MANAGER

    def test_get_user_not_found_raises(self, db) -> None:
        with pytest.raises(LookupError, match="not found"):
            UserService.get_user(9999)

    def test_list_users_returns_all(self, db) -> None:
        UserService.create_user("A", UserRole.EMPLOYEE, pin="1111")
        UserService.create_user("B", UserRole.MANAGER, pin="2222")
        users = UserService.list_users()
        assert len(users) == 2

    def test_authenticate_user_correct_pin(self, db) -> None:
        user = UserService.create_user(name="Charlie", role=UserRole.EMPLOYEE, pin="4321")
        authenticated = UserService.authenticate_user(user_id=user.id, pin="4321")
        assert authenticated.id == user.id

    def test_authenticate_user_wrong_pin_raises(self, db) -> None:
        user = UserService.create_user(name="Dave", role=UserRole.EMPLOYEE, pin="0000")
        with pytest.raises(PermissionError, match="Invalid PIN"):
            UserService.authenticate_user(user_id=user.id, pin="9999")

    def test_authenticate_user_not_found_raises(self, db) -> None:
        with pytest.raises(LookupError, match="not found"):
            UserService.authenticate_user(user_id=9999, pin="1234")


class TestUserCreateSchema:
    def test_pin_must_be_4_digits(self) -> None:
        with pytest.raises(ValidationError, match="4 digits"):
            UserCreate(name="X", role=UserRole.EMPLOYEE, pin="abc")

    def test_pin_too_short_raises(self) -> None:
        with pytest.raises(ValidationError, match="4 digits"):
            UserCreate(name="X", role=UserRole.EMPLOYEE, pin="12")

    def test_pin_too_long_raises(self) -> None:
        with pytest.raises(ValidationError, match="4 digits"):
            UserCreate(name="X", role=UserRole.EMPLOYEE, pin="12345")

    def test_blank_name_raises(self) -> None:
        with pytest.raises(ValidationError, match="blank"):
            UserCreate(name="   ", role=UserRole.EMPLOYEE, pin="1234")


# ===========================================================================
# ExpenseService — Creation
# ===========================================================================


class TestExpenseCreation:
    def test_create_expense_happy_path(self, db, employee) -> None:
        data = ExpenseCreate(title="Lunch", amount=25.00)
        expense = ExpenseService.create_expense(user_id=employee.id, data=data)

        assert expense.id is not None
        assert expense.title == "Lunch"
        assert expense.amount == 25.00
        assert expense.status == ExpenseStatus.DRAFT
        assert expense.user_id == employee.id

    def test_create_expense_negative_amount_raises(self, db, employee) -> None:
        """Pydantic must reject negative amounts before they reach the service."""
        with pytest.raises(ValidationError):
            ExpenseCreate(title="Bad", amount=-10.00)

    def test_create_expense_zero_amount_raises(self, db, employee) -> None:
        with pytest.raises(ValidationError):
            ExpenseCreate(title="Bad", amount=0)

    def test_create_expense_unknown_user_raises(self, db) -> None:
        data = ExpenseCreate(title="Lunch", amount=10.00)
        with pytest.raises(LookupError, match="not found"):
            ExpenseService.create_expense(user_id=9999, data=data)


# ===========================================================================
# ExpenseService — Update
# ===========================================================================


class TestExpenseUpdate:
    def test_update_draft_expense(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Old", amount=5.00)
        )
        updated = ExpenseService.update_expense(
            expense_id=expense.id,
            user_id=employee.id,
            data=ExpenseUpdate(title="New", amount=99.99),
        )
        assert updated.title == "New"
        assert updated.amount == 99.99

    def test_update_submitted_expense_raises(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Travel", amount=200.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)

        with pytest.raises(ValueError, match="DRAFT"):
            ExpenseService.update_expense(
                expense_id=expense.id,
                user_id=employee.id,
                data=ExpenseUpdate(amount=300.00),
            )

    def test_update_wrong_owner_raises(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Taxi", amount=15.00)
        )
        with pytest.raises(PermissionError, match="not the owner"):
            ExpenseService.update_expense(
                expense_id=expense.id,
                user_id=manager.id,
                data=ExpenseUpdate(amount=20.00),
            )


# ===========================================================================
# ExpenseService — State Machine
# ===========================================================================


class TestExpenseStateMachine:

    # --- Submit ---

    def test_submit_draft_expense(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Hotel", amount=350.00)
        )
        submitted = ExpenseService.submit_expense(
            expense_id=expense.id, user_id=employee.id
        )
        assert submitted.status == ExpenseStatus.SUBMITTED

    def test_submit_already_submitted_raises(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Hotel", amount=350.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)
        with pytest.raises(ValueError, match="DRAFT"):
            ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)

    def test_submit_wrong_owner_raises(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Conf", amount=500.00)
        )
        with pytest.raises(PermissionError, match="not the owner"):
            ExpenseService.submit_expense(expense_id=expense.id, user_id=manager.id)

    # --- Approve ---

    def test_approve_submitted_expense_by_manager(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Flight", amount=800.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)
        approved = ExpenseService.approve_expense(
            expense_id=expense.id, approver_id=manager.id
        )
        assert approved.status == ExpenseStatus.APPROVED

    def test_approve_by_employee_raises(self, db, employee) -> None:
        """Only MANAGERs may approve — employees must be rejected."""
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Software", amount=120.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)

        with pytest.raises(PermissionError, match="MANAGER"):
            ExpenseService.approve_expense(
                expense_id=expense.id, approver_id=employee.id
            )

    def test_approve_draft_expense_raises(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Books", amount=45.00)
        )
        with pytest.raises(ValueError, match="SUBMITTED"):
            ExpenseService.approve_expense(
                expense_id=expense.id, approver_id=manager.id
            )

    # --- Reject ---

    def test_reject_submitted_expense_by_manager(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Party", amount=2000.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)
        rejected = ExpenseService.reject_expense(
            expense_id=expense.id, approver_id=manager.id
        )
        assert rejected.status == ExpenseStatus.REJECTED

    def test_reject_by_employee_raises(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Party", amount=2000.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)
        with pytest.raises(PermissionError, match="MANAGER"):
            ExpenseService.reject_expense(
                expense_id=expense.id, approver_id=employee.id
            )

    def test_reject_draft_expense_raises(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Club", amount=300.00)
        )
        with pytest.raises(ValueError, match="SUBMITTED"):
            ExpenseService.reject_expense(
                expense_id=expense.id, approver_id=manager.id
            )

    # --- Full happy-path workflow ---

    def test_full_workflow_draft_to_approved(self, db, employee, manager) -> None:
        """
        End-to-end state machine validation:
        DRAFT → (edit) → DRAFT → SUBMITTED → APPROVED
        """
        # Create
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Laptop", amount=999.00)
        )
        assert expense.status == ExpenseStatus.DRAFT

        # Edit while in DRAFT
        expense = ExpenseService.update_expense(
            expense_id=expense.id,
            user_id=employee.id,
            data=ExpenseUpdate(amount=1200.00, description="MacBook Pro"),
        )
        assert expense.amount == 1200.00

        # Submit
        expense = ExpenseService.submit_expense(
            expense_id=expense.id, user_id=employee.id
        )
        assert expense.status == ExpenseStatus.SUBMITTED

        # Approve
        expense = ExpenseService.approve_expense(
            expense_id=expense.id, approver_id=manager.id
        )
        assert expense.status == ExpenseStatus.APPROVED

    def test_full_workflow_draft_to_rejected(self, db, employee, manager) -> None:
        """DRAFT → SUBMITTED → REJECTED"""
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Yacht rental", amount=50000.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)
        expense = ExpenseService.reject_expense(
            expense_id=expense.id, approver_id=manager.id
        )
        assert expense.status == ExpenseStatus.REJECTED


# ===========================================================================
# ExpenseService — Delete
# ===========================================================================


class TestExpenseDelete:
    def test_delete_draft_expense(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Misc", amount=5.00)
        )
        ExpenseService.delete_expense(expense_id=expense.id, user_id=employee.id)
        with pytest.raises(LookupError):
            ExpenseService.get_expense(expense.id)

    def test_delete_submitted_expense_raises(self, db, employee) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Misc", amount=5.00)
        )
        ExpenseService.submit_expense(expense_id=expense.id, user_id=employee.id)
        with pytest.raises(ValueError, match="DRAFT"):
            ExpenseService.delete_expense(expense_id=expense.id, user_id=employee.id)

    def test_delete_wrong_owner_raises(self, db, employee, manager) -> None:
        expense = ExpenseService.create_expense(
            user_id=employee.id, data=ExpenseCreate(title="Misc", amount=5.00)
        )
        with pytest.raises(PermissionError, match="not the owner"):
            ExpenseService.delete_expense(expense_id=expense.id, user_id=manager.id)
