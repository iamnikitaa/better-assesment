# Team Expense Approval System

A full-stack expense approval workflow: employees submit expenses, managers approve or reject them.

- **Backend** — Python  Flask  SQLAlchemy  Pydantic v2  itsdangerous
- **Frontend** — React 18  Vite  Axios
- **Database** — SQLite (relational, swappable for PostgreSQL — see [Known Limitations](#known-limitations))

> **AI Guidance file:** [AGENTS.md](AGENTS.md) — the authoritative architectural rulebook constraining all AI and human contributions.

---

## Project Structure

```
better-assesment/
 AGENTS.md                Architectural rules for AI agents & developers
 README.md
 backend/
    app.py               Application factory, error handlers, logging
    models.py            SQLAlchemy ORM (data layer only)
    schemas.py           Pydantic v2 validation + response serialisation
    services.py          All business logic & domain rules
    routes.py            Flask HTTP layer (parse  delegate  respond)
    requirements.txt
    pytest.ini
    tests/
        conftest.py          In-memory SQLite fixtures (per-test isolation)
        test_services.py     32 unit tests (service layer)
        test_routes.py       21 integration tests (HTTP end-to-end)
 frontend/
     index.html
     package.json
     vite.config.js
     src/
         main.jsx
         App.jsx              Login, token storage, routing
         components/
             ExpenseList.jsx        View + approve/reject (role-aware)
             SubmitExpenseForm.jsx  Create + submit expenses
```

---

## Running the Backend

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

API available at **http://localhost:5000**.

---

## Running the Tests

```bash
cd backend
pytest tests/ -v
```

53 tests run against a fresh in-memory SQLite database — no test data ever touches `expenses.db`.

---

## Running the Frontend

```bash
cd frontend
npm install
npm run dev
```

App available at **http://localhost:5173**.
Vite proxies `/api/*` to `http://localhost:5000` — the Flask backend must also be running.

---

## API Reference

Every protected route requires `Authorization: Bearer <token>` in the request header.
All error responses follow: `{ "error": "Human-readable message." }`

| Method | Path | Auth | Body | Description |
|--------|------|------|------|-------------|
| POST | `/api/users/` | — | `{ name, role, pin }` | Create user  returns `{ token, user }` |
| GET | `/api/users/` | — | — | List all users |
| GET | `/api/users/<id>` | — | — | Get user by ID |
| POST | `/api/users/login` | — | `{ user_id, pin }` | Login  returns `{ token, user }` |
| POST | `/api/expenses/` |  | `{ title, amount, description? }` | Create expense (DRAFT) |
| GET | `/api/expenses/` |  | — | List expenses (role-filtered server-side) |
| GET | `/api/expenses/<id>` |  | — | Get expense by ID |
| PATCH | `/api/expenses/<id>` |  | `{ title?, amount?, description? }` | Edit (DRAFT only) |
| POST | `/api/expenses/<id>/submit` |  | — | DRAFT  SUBMITTED |
| POST | `/api/expenses/<id>/approve` |  (MANAGER) | — | SUBMITTED  APPROVED |
| POST | `/api/expenses/<id>/reject` |  (MANAGER) | — | SUBMITTED  REJECTED |
| DELETE | `/api/expenses/<id>` |  | — | Delete (DRAFT only) |

---

## Quick-start Walkthrough (curl)

```bash
# 1. Create an employee (returns token)
curl -X POST http://localhost:5000/api/users/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "role": "EMPLOYEE", "pin": "1234"}'
#  { "token": "...", "user": { "id": 1, "name": "Alice", "role": "EMPLOYEE" } }

# 2. Create a manager
curl -X POST http://localhost:5000/api/users/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Bob", "role": "MANAGER", "pin": "5678"}'
#  { "token": "...", "user": { "id": 2, ... } }

# 3. Login as Alice (or reuse the token from step 1)
TOKEN=$(curl -s -X POST http://localhost:5000/api/users/login \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1, "pin": "1234"}' | python -c "import sys,json; print(json.load(sys.stdin)['token'])")

# 4. Alice creates an expense
curl -X POST http://localhost:5000/api/expenses/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"title": "Laptop", "amount": 1200.00}'

# 5. Alice submits it
curl -X POST http://localhost:5000/api/expenses/1/submit \
  -H "Authorization: Bearer $TOKEN"

# 6. Bob approves it (use Bob's token)
MGR_TOKEN=<bobs_token>
curl -X POST http://localhost:5000/api/expenses/1/approve \
  -H "Authorization: Bearer $MGR_TOKEN"
```

---

## Key Technical Decisions

### 1. Three-layer service architecture (not MVC)
Controllers in MVC tend to accumulate business logic. A strict three-layer model — **routes  services  models** — was chosen to isolate HTTP concerns from domain rules. `routes.py` only parses and delegates; `services.py` is the single source of truth for business rules; `models.py` carries no logic at all. This makes each layer independently testable and replaceable.

### 2. Pydantic v2 for schema validation at the boundary
All API input is parsed by a Pydantic schema before reaching the service layer, so services can assume valid data. This avoids defensive checks scattered throughout business logic. Pydantic v2's `model_config = ConfigDict(from_attributes=True)` allows direct ORM object serialisation for responses.

### 3. Signed Bearer tokens instead of sessions
`itsdangerous.URLSafeSerializer` was chosen over Flask sessions or JWTs because it ships with Flask (zero extra dependencies), is trivially auditable, and provides cryptographic tamper-resistance. `user_id` and `approver_id` are **never** accepted from the request body — identity comes exclusively from the verified token, preventing privilege escalation.

### 4. Role-based filtering enforced server-side
Earlier versions filtered expenses client-side (hiding DRAFTs from managers in the React component). This was identified as a correctness gap — a client can trivially bypass frontend filtering. The filtering was moved into `ExpenseService.list_expenses_for_user()` so the server is the authority.

### 5. SQLite for development, designed for PostgreSQL migration
SQLite removes environment setup friction for development and testing. The only SQLite-specific binding is the `SQLALCHEMY_DATABASE_URI` string in `app.py`. Switching to PostgreSQL requires changing one config value.

### 6. In-memory SQLite per-test with full teardown
Each test function gets a fresh database created and dropped within an `app_context()`. This eliminates shared state between tests and avoids the need for any test data cleanup logic.

---

## AI Usage

This project was built with AI assistance (GitHub Copilot / Claude). The approach taken:

1. **Constrained generation** — [AGENTS.md](AGENTS.md) was written first and used as the system prompt / context for every AI interaction. It defines layer boundaries, validation rules, error-mapping contracts, and testing conventions. This prevented AI from placing business logic in routes or skipping type hints.

2. **Critical review of generated code** — An AI-generated first version of the auth system accepted `user_id` directly from the request body (a common pattern in tutorials). This was identified as a privilege escalation vulnerability during a structured architecture review and corrected: identity is now derived exclusively from the signed token.

3. **AI-generated tests verified manually** — The 53-test suite was generated with AI assistance but every test was read for correctness. Tests that used `except Exception` (masking the wrong exception type) were found and fixed to use the specific `ValidationError` class.

4. **AI did not introduce new architectural layers** — All structural decisions (three-layer, Pydantic boundary, token auth) were made by the developer; AI was used to implement them, not design them.

---

## Known Limitations

| Limitation | Impact | Recommended fix |
|---|---|---|
| SQLite in production | No concurrent writes; single-file storage | Switch to PostgreSQL |
| No token expiry | A leaked token is valid indefinitely | Use `URLSafeTimedSerializer` with `max_age` |
| No rate-limiting on `/login` | Brute-force PIN attacks possible | Add Flask-Limiter |
| `SECRET_KEY` is a hardcoded default | Tokens can be forged if default not changed | Set via environment variable |
| 4-digit PINs | Low entropy (10,000 possible values) | Increase to 6 digits or use passwords |

---

## Extension Approach

The architecture is designed to grow without widespread changes:

- **New expense states** (e.g., `PENDING_FINANCE`): add the value to the `ExpenseStatus` enum in `models.py`, add a transition method in `services.py`, add a route in `routes.py`. No other files need to change.
- **New user roles** (e.g., `FINANCE`): add to `UserRole` enum, add role checks in the relevant service methods.
- **Notifications** (e.g., email on approval): add a `NotificationService` in `services.py`; call it from `approve_expense()` after the DB commit. Routes and models are untouched.
- **PostgreSQL**: change `SQLALCHEMY_DATABASE_URI` in `app.py` (or set it via env var). No other code changes.
- **Token expiry**: swap `URLSafeSerializer` for `URLSafeTimedSerializer` and add `max_age` to `s.loads()`. Change is isolated to `_generate_token()` and `_require_auth()` in `routes.py`.

---

## Architecture Rules Summary

See [AGENTS.md](AGENTS.md) for the full rulebook. The three golden rules:

1. **`routes.py`** may only parse HTTP input and call a service method.
2. **`services.py`** owns all business logic and is free of Flask imports.
3. **`schemas.py`** rejects invalid data before it reaches any service.
