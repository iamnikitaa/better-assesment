# AGENTS.md — Architectural Rulebook

This file is the authoritative guide for any AI agent (Copilot, GPT, Gemini, etc.) contributing
to this codebase. Violations of the rules below will cause automated review failures.

---

## 1. Project Overview

**Team Expense Approval System** — Employees submit expenses; Managers approve or reject them.

### Domain Entities
| Entity  | Fields                                                                        |
|---------|-------------------------------------------------------------------------------|
| User    | `id`, `name`, `role` (`EMPLOYEE` \| `MANAGER`)                               |
| Expense | `id`, `title`, `amount`, `description`, `status`, `user_id`, timestamps      |

### Expense Lifecycle (State Machine)
```
DRAFT ──submit──► SUBMITTED ──approve──► APPROVED
                      │
                      └──reject──► REJECTED
```

---

## 2. Architecture: Service Layer Pattern

This project enforces a **strict three-layer architecture**. Each layer has a single responsibility.

```
HTTP Request
    │
    ▼
┌─────────────┐
│  routes.py  │  Layer 1 — Transport Layer
│  (Flask)    │  Parses HTTP input, validates via Pydantic, returns HTTP responses.
└──────┬──────┘
       │ calls only Service methods
       ▼
┌─────────────┐
│ services.py │  Layer 2 — Business Logic Layer
│             │  Enforces ALL domain rules. The only place business logic lives.
└──────┬──────┘
       │ calls only ORM models
       ▼
┌─────────────┐
│  models.py  │  Layer 3 — Data Layer
│ (SQLAlchemy)│  Defines DB schema. No logic whatsoever.
└─────────────┘
```

### RULE: routes.py must NEVER:
- Query the database directly (no `db.session.query(...)` or `Model.query...`).
- Contain `if/else` business logic (e.g., role checks, state machine transitions).
- Import from `models.py` directly for querying purposes.

### RULE: services.py must NEVER:
- Import Flask (`request`, `jsonify`, `abort`, etc.).
- Know anything about HTTP status codes.
- Return `Response` objects.

### RULE: models.py must NEVER:
- Contain business logic, validation, or computation.

---

## 3. Validation with Pydantic

All data entering the system (API request bodies) **must** be validated by a Pydantic schema
defined in `backend/schemas.py` **before** reaching the service layer.

### Rules
- All input schemas use `model_validator` or `field_validator` to enforce constraints.
- **Negative or zero amounts are a hard error** — raise `ValueError` in the schema.
- All output (API responses) must also be serialized through a Pydantic response schema.
- Use **Pydantic v2** syntax (`model_config = ConfigDict(from_attributes=True)`).

---

## 4. Type Safety

Every Python function in this codebase **must** have full type hints on:
- All parameters.
- Return types.

```python
# CORRECT
def get_expense(self, expense_id: int) -> Expense:
    ...

# WRONG — missing return type
def get_expense(self, expense_id: int):
    ...
```

Use `Optional[T]` (or `T | None`) for nullable values. Never use bare `Any`.

---

## 5. Error Handling Contract

Services raise **standard Python exceptions**. Routes catch them and map to HTTP status codes.

| Exception Class       | HTTP Status | Meaning                          |
|-----------------------|-------------|----------------------------------|
| `ValueError`          | 400         | Bad input / business rule violation |
| `PermissionError`     | 403         | Actor lacks required role        |
| `LookupError`         | 404         | Resource not found               |
| `abort(401)`          | 401         | Missing or invalid Bearer token  |

A global `HTTPException` handler in `app.py` converts all `abort()` calls to JSON. 
A global `Exception` handler catches unexpected 500s and logs a full traceback.

All error responses follow this JSON shape:
```json
{ "error": "Human-readable message describing what went wrong." }
```

---

## 6. Testing Rules

- Tests live in `backend/tests/`.
- `conftest.py` **must** configure an **in-memory SQLite** database — tests never touch the real DB.
- Each test is isolated: the DB is created and torn down per test function.
- `test_services.py` — unit tests calling the **Service layer directly** (no HTTP).
- `test_routes.py` — integration tests using the **Flask test client** (`client` fixture) calling HTTP endpoints end-to-end.
- Test naming: `test_<what>_<condition>` (e.g., `test_create_expense_negative_amount_raises`).
- Always use the specific exception class in `pytest.raises(...)` — never `Exception`.

---

## 7. File Responsibility Map

| File              | Responsibility                                      | May Import From         |
|-------------------|-----------------------------------------------------|-------------------------|
| `models.py`       | SQLAlchemy ORM class definitions only               | SQLAlchemy              |
| `schemas.py`      | Pydantic input/output schemas with validation       | Pydantic, `models.py`   |
| `services.py`     | All business logic, state transitions, DB ops       | `models.py`, `schemas.py` |
| `routes.py`       | HTTP parsing, schema instantiation, service calls   | `services.py`, `schemas.py` |
| `app.py`          | Application factory, DB init, blueprint registration | All of the above        |

---

## 8. Adding New Features — Checklist

When an AI agent adds a new feature, it MUST:

1. [ ] Add the SQLAlchemy model to `models.py` (data only).
2. [ ] Add Pydantic request + response schemas to `schemas.py`.
3. [ ] Add business logic method to the appropriate service class in `services.py`.
4. [ ] Add a route to `routes.py` that delegates immediately to the service.
5. [ ] Add at least two tests: one happy path, one error/edge case — in both `test_services.py` and `test_routes.py`.
6. [ ] Ensure all new functions have complete type hints.
7. [ ] Update this `AGENTS.md` if new domain rules are introduced.

---

## 9. Authentication Contract

The API uses **signed Bearer tokens** (via `itsdangerous.URLSafeSerializer` keyed by `SECRET_KEY`).

### Login flow
```
POST /api/users/login  { user_id, pin }  →  { token, user }
```
All subsequent requests must include:
```
Authorization: Bearer <token>
```

### Rules
- Every expense route (read and write) calls `_require_auth()` in `routes.py` which decodes the token and returns the `user_id`.
- `user_id` / `approver_id` are **never** accepted from the request body — they come from the verified token only.
- A missing or tampered token results in HTTP 401 (JSON body: `{"error": "..."}`).
- `_require_auth()` and `_generate_token()` live in `routes.py` (transport layer). Services have no knowledge of tokens.
- `SECRET_KEY` defaults to `"change-me-in-production"`. **Override it with a long random string in production.**

---

## 10. Known Limitations

| Limitation | Impact | Recommended fix |
|---|---|---|
| SQLite in production | No concurrent writes; single-file storage | Switch to PostgreSQL |
| No token expiry | A leaked token is valid indefinitely | Use `URLSafeTimedSerializer` with `max_age` |
| No rate-limiting on `/login` | Brute-force PIN attacks possible | Add Flask-Limiter |
| `SECRET_KEY` is a hardcoded default | Tokens can be forged if default not changed | Set via env variable |
| PINs are only 4 digits | Low entropy (10 000 possible values) | Increase to 6 digits or use passwords |
