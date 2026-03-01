"""
services.py — Business Logic Layer

ALL domain rules live here. This layer is the single source of truth for:
  - State machine transitions (DRAFT → SUBMITTED → APPROVED/REJECTED)
  - Authorization checks (only MANAGERs may approve)
  - Data integrity (no edits outside DRAFT, no negative amounts)

Rules (from AGENTS.md §2):
  - NEVER import Flask (request, jsonify, abort, etc.)
  - NEVER return HTTP Response objects
  - NEVER reference HTTP status codes
  - Raise plain Python exceptions; routes.py maps them to HTTP codes
"""

from __future__ import annotations

from typing import List, Optional

from werkzeug.security import check_password_hash, generate_password_hash

from models import Expense, ExpenseStatus, User, UserRole, db
from schemas import ExpenseCreate, ExpenseUpdate


class UserService:
    """Operations on User entities."""

    @staticmethod
    def create_user(name: str, role: UserRole, pin: str) -> User:
        """Persist a new User with a hashed PIN and return it."""
        user = User(name=name, role=role, pin_hash=generate_password_hash(pin))
        db.session.add(user)
        db.session.commit()
        return user

    @staticmethod
    def authenticate_user(user_id: int, pin: str) -> User:
        """
        Verify the PIN for a given user.
        Raises LookupError if user does not exist.
        Raises PermissionError if the PIN is wrong or the user has no PIN set.
        """
        user = UserService.get_user(user_id)
        if user.pin_hash is None or not check_password_hash(user.pin_hash, pin):
            raise PermissionError("Invalid PIN")
        return user

    @staticmethod
    def get_user(user_id: int) -> User:
        """Return a User by primary key or raise LookupError."""
        user: Optional[User] = db.session.get(User, user_id)
        if user is None:
            raise LookupError(f"User with id={user_id} not found")
        return user

    @staticmethod
    def list_users() -> List[User]:
        """Return all users."""
        return db.session.execute(db.select(User)).scalars().all()


class ExpenseService:
    """Operations on Expense entities, enforcing all domain rules."""

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    @staticmethod
    def get_expense(expense_id: int) -> Expense:
        """Return an Expense by primary key or raise LookupError."""
        expense: Optional[Expense] = db.session.get(Expense, expense_id)
        if expense is None:
            raise LookupError(f"Expense with id={expense_id} not found")
        return expense

    @staticmethod
    def list_expenses(user_id: Optional[int] = None) -> List[Expense]:
        """Return all expenses, optionally filtered by owner."""
        query = db.select(Expense)
        if user_id is not None:
            query = query.where(Expense.user_id == user_id)
        return db.session.execute(query).scalars().all()

    @staticmethod
    def list_expenses_for_user(requester_id: int) -> List[Expense]:
        """
        Return expenses filtered by the requester's role.

        Domain rules enforced:
          - MANAGER: all non-DRAFT expenses (drafts are private to employees).
          - EMPLOYEE: only their own expenses (all statuses).
        """
        requester = UserService.get_user(requester_id)
        if requester.role == UserRole.MANAGER:
            query = db.select(Expense).where(Expense.status != ExpenseStatus.DRAFT)
            return db.session.execute(query).scalars().all()
        return db.session.execute(
            db.select(Expense).where(Expense.user_id == requester_id)
        ).scalars().all()

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    @staticmethod
    def create_expense(user_id: int, data: ExpenseCreate) -> Expense:
        """
        Create a new expense in DRAFT status.

        Domain rules enforced:
          - The submitting user must exist.
          - Amount validation is already guaranteed by ExpenseCreate schema.
        """
        # Confirm the owner exists (raises LookupError if not)
        UserService.get_user(user_id)

        expense = Expense(
            title=data.title,
            amount=data.amount,
            description=data.description,
            status=ExpenseStatus.DRAFT,
            user_id=user_id,
        )
        db.session.add(expense)
        db.session.commit()
        return expense

    @staticmethod
    def update_expense(expense_id: int, user_id: int, data: ExpenseUpdate) -> Expense:
        """
        Update an expense's fields.

        Domain rules enforced:
          - Expense must exist.
          - Expense must be in DRAFT status — editing a submitted or decided
            expense is not permitted.
          - Only the owner may edit their expense.
        """
        expense = ExpenseService.get_expense(expense_id)

        if expense.status != ExpenseStatus.DRAFT:
            raise ValueError(
                f"Expense id={expense_id} cannot be edited because its status "
                f"is '{expense.status}'. Only DRAFT expenses may be modified."
            )

        if expense.user_id != user_id:
            raise PermissionError(
                f"User id={user_id} is not the owner of expense id={expense_id}"
            )

        if data.title is not None:
            expense.title = data.title
        if data.amount is not None:
            expense.amount = data.amount
        if data.description is not None:
            expense.description = data.description

        db.session.commit()
        return expense

    @staticmethod
    def submit_expense(expense_id: int, user_id: int) -> Expense:
        """
        Transition an expense from DRAFT → SUBMITTED.

        Domain rules enforced:
          - Only the owner may submit.
          - Only DRAFT expenses may be submitted.
        """
        expense = ExpenseService.get_expense(expense_id)

        if expense.user_id != user_id:
            raise PermissionError(
                f"User id={user_id} is not the owner of expense id={expense_id}"
            )

        if expense.status != ExpenseStatus.DRAFT:
            raise ValueError(
                f"Expense id={expense_id} cannot be submitted because its "
                f"current status is '{expense.status}'. Only DRAFT expenses "
                "may be submitted."
            )

        expense.status = ExpenseStatus.SUBMITTED
        db.session.commit()
        return expense

    @staticmethod
    def _assert_manager(approver_id: int) -> User:
        """Shared guard: look up the acting user and assert MANAGER role."""
        approver = UserService.get_user(approver_id)
        if approver.role != UserRole.MANAGER:
            raise PermissionError(
                f"User id={approver_id} has role '{approver.role}'. "
                "Only users with the MANAGER role may approve or reject expenses."
            )
        return approver

    @staticmethod
    def approve_expense(expense_id: int, approver_id: int) -> Expense:
        """
        Transition an expense from SUBMITTED → APPROVED.

        Domain rules enforced:
          - The acting user must be a MANAGER.
          - Expense must be in SUBMITTED status.
        """
        ExpenseService._assert_manager(approver_id)

        expense = ExpenseService.get_expense(expense_id)

        if expense.status != ExpenseStatus.SUBMITTED:
            raise ValueError(
                f"Expense id={expense_id} cannot be approved because its "
                f"current status is '{expense.status}'. Only SUBMITTED expenses "
                "may be approved."
            )

        expense.status = ExpenseStatus.APPROVED
        db.session.commit()
        return expense

    @staticmethod
    def reject_expense(expense_id: int, approver_id: int) -> Expense:
        """
        Transition an expense from SUBMITTED → REJECTED.

        Domain rules enforced:
          - The acting user must be a MANAGER.
          - Expense must be in SUBMITTED status.
        """
        ExpenseService._assert_manager(approver_id)

        expense = ExpenseService.get_expense(expense_id)

        if expense.status != ExpenseStatus.SUBMITTED:
            raise ValueError(
                f"Expense id={expense_id} cannot be rejected because its "
                f"current status is '{expense.status}'. Only SUBMITTED expenses "
                "may be rejected."
            )

        expense.status = ExpenseStatus.REJECTED
        db.session.commit()
        return expense

    @staticmethod
    def delete_expense(expense_id: int, user_id: int) -> None:
        """
        Delete an expense permanently.

        Domain rules enforced:
          - Only the owner may delete.
          - Only DRAFT expenses may be deleted.
        """
        expense = ExpenseService.get_expense(expense_id)

        if expense.user_id != user_id:
            raise PermissionError(
                f"User id={user_id} is not the owner of expense id={expense_id}"
            )

        if expense.status != ExpenseStatus.DRAFT:
            raise ValueError(
                f"Expense id={expense_id} cannot be deleted because its status "
                f"is '{expense.status}'. Only DRAFT expenses may be deleted."
            )

        db.session.delete(expense)
        db.session.commit()
