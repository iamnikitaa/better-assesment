"""
models.py — Data Layer

SQLAlchemy ORM definitions ONLY.
No business logic, no validation, no computation.
See AGENTS.md §7 for rules governing this file.
"""

import enum
from datetime import datetime
from typing import Optional

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class UserRole(str, enum.Enum):
    EMPLOYEE = "EMPLOYEE"
    MANAGER = "MANAGER"


class ExpenseStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class User(db.Model):
    __tablename__ = "users"

    id: int = db.Column(db.Integer, primary_key=True)
    name: str = db.Column(db.String(120), nullable=False)
    role: str = db.Column(
        db.Enum(UserRole), nullable=False, default=UserRole.EMPLOYEE
    )
    pin_hash: Optional[str] = db.Column(db.String(256), nullable=True)

    expenses = db.relationship("Expense", back_populates="owner", lazy="select")

    def __repr__(self) -> str:
        return f"<User id={self.id} name={self.name!r} role={self.role}>"


class Expense(db.Model):
    __tablename__ = "expenses"

    id: int = db.Column(db.Integer, primary_key=True)
    title: str = db.Column(db.String(200), nullable=False)
    amount: float = db.Column(db.Float, nullable=False)
    description: str = db.Column(db.Text, nullable=True)
    status: str = db.Column(
        db.Enum(ExpenseStatus), nullable=False, default=ExpenseStatus.DRAFT
    )

    user_id: int = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    owner = db.relationship("User", back_populates="expenses")

    created_at: datetime = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at: datetime = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<Expense id={self.id} title={self.title!r} status={self.status}>"
