"""
schemas.py — Validation Layer

Pydantic v2 schemas for ALL API input and output.
Validation errors are raised here before data ever reaches a service.
See AGENTS.md §3 for rules governing this file.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from models import ExpenseStatus, UserRole


# ---------------------------------------------------------------------------
# User schemas
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    name: str
    role: UserRole = UserRole.EMPLOYEE
    pin: str

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be blank")
        return v.strip()

    @field_validator("pin")
    @classmethod
    def pin_must_be_4_digits(cls, v: str) -> str:
        if not v.isdigit() or len(v) != 4:
            raise ValueError("PIN must be exactly 4 digits (0-9)")
        return v


class LoginRequest(BaseModel):
    user_id: int
    pin: str

    @field_validator("pin")
    @classmethod
    def pin_must_be_4_digits(cls, v: str) -> str:
        if not v.isdigit() or len(v) != 4:
            raise ValueError("PIN must be exactly 4 digits (0-9)")
        return v


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: UserRole


# ---------------------------------------------------------------------------
# Expense schemas
# ---------------------------------------------------------------------------


class ExpenseCreate(BaseModel):
    title: str
    amount: float
    description: Optional[str] = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank")
        return v.strip()

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("amount must be a positive number greater than zero")
        return v


class ExpenseUpdate(BaseModel):
    """All fields are optional — only provided fields are updated."""

    title: Optional[str] = None
    amount: Optional[float] = None
    description: Optional[str] = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("title must not be blank")
        return v.strip() if v is not None else v

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("amount must be a positive number greater than zero")
        return v

    @model_validator(mode="after")
    def at_least_one_field_required(self) -> "ExpenseUpdate":
        if self.title is None and self.amount is None and self.description is None:
            raise ValueError("at least one field (title, amount, description) must be provided")
        return self


class LoginResponse(BaseModel):
    """Returned by POST /api/users/login on success."""

    token: str
    user: UserResponse


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: float
    description: Optional[str]
    status: ExpenseStatus
    user_id: int
    created_at: datetime
    updated_at: datetime
