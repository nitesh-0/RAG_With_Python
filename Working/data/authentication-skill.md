---
name: jwt-refresh-rotation-auth
description: Implement email/password authentication for a FastAPI + SQLAlchemy + PostgreSQL backend using short-lived JWT access tokens and database-backed, rotating refresh tokens. Each login is a token "family"; reuse of a refresh token revokes the family. The client learns why its session ended (normal logout vs. suspicious activity) through machine-readable error codes. Use when a project needs login, refresh, logout, current-user, and role-based access control.
---

# Skill: JWT Authentication with Refresh-Token Rotation and Reuse Detection

You are implementing a specific authentication design that the human architect has chosen. **Do not substitute a different design.** Do not switch to sessions or cookies-only auth, do not drop refresh-token storage, and do not add OAuth providers. This skill defines the architecture, the rules that must never break, and a reference implementation that has been run and tested. Your job is to fit it into the target project's conventions and verify it.

If something in the target project makes a rule in this file impossible to follow, **stop and ask the human**. Do not quietly work around it.

---

## 1. What this system does

| Capability | Behaviour |
|---|---|
| Login | `POST /auth/login` with `{email, password}` returns an access token (15 min) and a refresh token (7 days). |
| Authenticated requests | `Authorization: Bearer <access_token>`. The server verifies the signature and expiry, then loads the user **from the database** on every request. |
| Roles | `require_admin` / `require_superadmin` dependencies. The role always comes from the DB row and never from the token. |
| Refresh | `POST /auth/refresh` with `{refresh_token}`. The old refresh token is marked used and a new pair is returned (**rotation**). |
| Reuse detection | If a refresh token that was already used is presented again, the **whole login session (family)** is revoked with reason `reuse_detected`. |
| Logout | `POST /auth/logout` with `{refresh_token}` revokes the family with reason `logout`. Returns 204 and is safe to repeat. |
| Why the session ended | Every 401 carries a `code`. A dead session reports `SESSION_LOGGED_OUT`, `SESSION_REVOKED_SUSPICIOUS`, or `SESSION_EXPIRED`, so the client can show a calm notice or a security warning. |

### Flow

```text
login ──► family F created ──► R1 stored (hash only)
             │
refresh(R1) ─┼─► R1.used_at = now, R1.replaced_by = R2 ──► R2 stored
             │
refresh(R1) again ──► R1 already used ──► REUSE: revoke all of F (reason=reuse_detected)
             │                              └─► 401 SESSION_REVOKED_SUSPICIOUS
refresh(R2) ──► R2 revoked, reason=reuse_detected ──► 401 SESSION_REVOKED_SUSPICIOUS
             │                                         (the real user sees the warning)
logout(R2) ──► revoke all of F (reason=logout) ──► later refresh ──► 401 SESSION_LOGGED_OUT
```

Why reuse means theft: a correct client sends each refresh token **once** and then switches to the new one. So if a used token arrives again, two parties hold copies of the session. The server cannot tell which one is legitimate, so it ends the session for both. The legitimate user logs in again, and the attacker cannot.

---

## 2. Non-negotiable invariants

Every item here must hold in the final code. Section 13 tests each one.

1. **Passwords** are hashed with Argon2 (`pwdlib` `PasswordHash.recommended()`). They are never stored, logged, or returned in plain text.
2. **Login errors are identical** for an unknown email and a wrong password: same status, same message, same code. Emails are normalised to lowercase before lookup and before saving.
3. **The JWT secret** comes only from the environment. The settings field has **no default**, so the app refuses to start without it. The secret is never committed, printed, or logged. `.env.example` has a placeholder only.
4. **The algorithm is pinned** on decode: `algorithms=[settings.jwt_algorithm]`. Never read the algorithm from the token header. `alg=none` must be rejected.
5. **Required claims are enforced** on decode (`options={"require": [...]}`), and a `type` claim (`access` / `refresh`) is checked. A refresh token must never work as an access token, and the reverse.
6. **Authorization uses the DB**. `get_current_user` loads the user by `sub` on every request. The `role` claim is informational only. A deleted user gets 401 immediately.
7. **Refresh tokens are stored only as a SHA-256 hash** (`token_hash`, unique). The raw token exists only in the response to the client.
8. **The refresh row is locked** with `SELECT … FOR UPDATE` before its state is checked, so concurrent refreshes of one token run one after another. Exactly one succeeds.
9. **Rotation is atomic**: the new row is inserted and the old row marked `used_at` + `replaced_by_token_id` in **one commit**. `db.flush()` the new row before pointing the foreign key at it.
10. **On reuse, commit the revocation *before* raising** the 401. Otherwise the request-scoped session rolls the revocation back.
11. **Every revoked row stores a `revoked_reason`.** A database CHECK enforces `(revoked_at IS NULL) = (revoked_reason IS NULL)`.
12. **The first reason wins.** `revoke_family` only touches rows where `revoked_at IS NULL`, so a later logout cannot overwrite a `reuse_detected` alarm.
13. **A token from an already-ended session reports the stored reason and changes nothing.** Replaying an old token after a normal logout must give `SESSION_LOGGED_OUT`, not a false theft alarm.
14. **Each login creates a new `family_id`.** Revoking one family never affects another session of the same user.
15. **Alembic owns the schema.** Never call `Base.metadata.create_all()` in app code. Write the CHECK constraints in the migration by hand, because autogenerate does not detect them.
16. **Clients branch on `code`, never on `detail` text.**

---

## 3. Decisions and defaults

Use these defaults unless the project or the human says otherwise. List every deviation in your final report.

| Decision | Default | Notes |
|---|---|---|
| Access-token lifetime | 15 minutes | This is also the longest an access token survives logout or an alarm. |
| Refresh-token lifetime | 7 days | Absolute lifetime per token; each rotation issues a fresh 7 days. |
| Algorithm | HS256 with a random secret of at least 32 bytes | Generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. |
| Login body | JSON `{email, password}` | Not the OAuth2 password form. Swagger uses `HTTPBearer`: paste the access token into **Authorize**. |
| Refresh-token transport | JSON body | An httpOnly cookie is an optional extension (section 15). |
| JWT library | `pyjwt` | |
| Password hashing | `pwdlib[argon2]` | |
| DB access | Synchronous SQLAlchemy 2.x | For async, see section 11. |

---

## 4. Data model

### Requirements on the existing `users` table

The user model must have: `id` (PK), `email` (unique, stored lowercase), `password_hash`, and `role` (if the project has roles). It also needs this relationship:

```python
refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
    back_populates="user",
    passive_deletes=True,   # let PostgreSQL's ON DELETE CASCADE remove tokens
)
```

### `refresh_tokens` table

| Column | Type | Meaning |
|---|---|---|
| `id` | UUID PK | Also the JWT `jti`. Generated in Python (`uuid.uuid4()`) because the JWT must contain it before the row is saved. |
| `user_id` | FK `users.id`, `ON DELETE CASCADE`, indexed | Owner. |
| `family_id` | UUID, indexed | One login session. All rotations share it. |
| `token_hash` | `String(64)`, unique | SHA-256 hex of the full JWT. A fast hash is correct here: the token is long and random, and the hash must be deterministic so it can be looked up. |
| `expires_at` | timestamptz | Matches the JWT `exp`. |
| `used_at` | timestamptz, nullable | Set when this token is rotated. |
| `revoked_at` | timestamptz, nullable | Set on **every** row of the family when the session ends. |
| `revoked_reason` | `String(32)`, nullable, CHECK in (`logout`, `reuse_detected`) | **Why** the session ended. Present exactly when `revoked_at` is. |
| `replaced_by_token_id` | self-FK, `ON DELETE SET NULL` | The chain of rotations. |
| `created_at` | timestamptz, `server_default now()` | |

Why the table has `used_at`, `revoked_at` **and** `revoked_reason`:
- `used_at` means this token was rotated (normal).
- `revoked_at` means the session is over.
- `revoked_reason` records why: a normal logout, or a theft alarm.

Without the reason, logout and theft leave identical rows, and the client cannot be told which happened.

---

## 5. Token design

**Access token** (signed, never stored):

| Claim | Value |
|---|---|
| `sub` | user id as a string |
| `role` | user role (informational only) |
| `type` | `"access"` |
| `iat`, `exp` | now, now + 15 min |

**Refresh token** (signed, and stored as a hash):

| Claim | Value |
|---|---|
| `sub` | user id as a string |
| `jti` | row id (UUID) |
| `family_id` | session id (UUID) |
| `type` | `"refresh"` |
| `iat`, `exp` | now, now + 7 days |

Tokens carry no email, no password, and no personal data. The payload of a JWT is readable by anyone who has the token; only its integrity is protected.

---

## 6. Error contract

Every 401/403 response body has the shape:

```json
{ "detail": "human-readable text for developers", "code": "MACHINE_READABLE_CODE" }
```

| Code | Status | When | What the client should do | Message to show the user |
|---|---|---|---|---|
| `INVALID_CREDENTIALS` | 401 | Login: unknown email **or** wrong password | Stay on the login form | "Incorrect email or password." |
| `NOT_AUTHENTICATED` | 401 | No `Authorization` header | Go to login | none |
| `ACCESS_TOKEN_EXPIRED` | 401 | Access token past `exp` | **Silently call `/auth/refresh`** and retry the request once | none |
| `INVALID_TOKEN` | 401 | Bad signature, wrong `type`, malformed, unknown row, hash mismatch | Clear tokens, go to login | "Please sign in again." |
| `USER_NOT_FOUND` | 401 | Valid token, but the user was deleted | Clear tokens, go to login | "Please sign in again." |
| `SESSION_EXPIRED` | 401 | Refresh token past `exp` | Clear tokens, go to login | ℹ️ "Your session expired. Please sign in again." |
| `SESSION_LOGGED_OUT` | 401 | Refresh token belongs to a family revoked by logout | Clear tokens, go to login | ℹ️ "You've been signed out." |
| `SESSION_REVOKED_SUSPICIOUS` | 401 | Reuse was detected now, or earlier for this family | Clear tokens, go to login, **show the warning** | ⚠️ see below |
| `FORBIDDEN` | 403 | Authenticated, but the role is too low | Stay signed in and show "no access" | "You don't have permission to do that." |

**The suspicious-activity warning** should be visually distinct (a warning style, not an info toast) and should stay on screen until dismissed:

> **You were signed out for your security.**
> Your session was used from two places at once, which can mean someone else got a copy of your sign-in. Please sign in again. If this wasn't you, change your password.

Who sees it:
- The legitimate user sees it on their next refresh. That happens within about 15 minutes, when their access token expires, or immediately if the alarm was triggered by their own refresh.
- The attacker sees the same response. That is acceptable: it only tells them they were detected.

---

## 7. Endpoint contract

| Method and path | Body | Success | Failures |
|---|---|---|---|
| `POST /auth/login` | `{email, password}` | 200 `{access_token, refresh_token, token_type: "bearer"}` | 401 `INVALID_CREDENTIALS`, 422 validation |
| `POST /auth/refresh` | `{refresh_token}` | 200 new pair | 401 `INVALID_TOKEN`, `SESSION_EXPIRED`, `SESSION_LOGGED_OUT`, `SESSION_REVOKED_SUSPICIOUS` |
| `POST /auth/logout` | `{refresh_token}` | 204 (also when repeated, and on an already-revoked family) | 401 `INVALID_TOKEN`, `SESSION_EXPIRED` |
| `GET /auth/me` | none (Bearer) | 200 user (no `password_hash`) | 401 `NOT_AUTHENTICATED`, `ACCESS_TOKEN_EXPIRED`, `INVALID_TOKEN`, `USER_NOT_FOUND` |

---

## 8. Reference implementation

This code was run and tested together, on PostgreSQL. The package root is shown as `app`; replace it with the project's package name. The layout assumed is shown below. If the project's structure differs, follow the project's structure (see section 11).

```text
app/
  core/
    config.py          settings (JWT fields)
    security.py        hashing + token create/decode
    exceptions.py      AppError with code, AuthErrorCode, handler
    dependencies.py    get_current_user, require_admin, require_superadmin
    enums.py           Role (already exists in most projects)
  modules/
    users/models.py    User (+ refresh_tokens relationship)
    auth/
      models.py        RefreshToken, RevokeReason
      schemas.py       LoginRequest, RefreshTokenRequest, TokenResponse
      service.py       login, refresh, logout, revoke_family, ...
      router.py        /auth endpoints
  main.py              exception handler + router registration
alembic/
  env.py               imports app.modules.auth.models
  versions/<rev>_create_refresh_tokens.py
```

Dependencies to add (announce them before adding):

```bash
uv add pyjwt "pwdlib[argon2]"
```

### 8.1 `app/core/config.py` (JWT fields)

```python
class Settings(BaseSettings):
    # ... existing fields ...

    # No default: the application refuses to start without a real secret.
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
```

`.env` (git-ignored) holds the real value. `.env.example` (committed) holds placeholders:

```dotenv
JWT_SECRET_KEY=change-me-to-a-long-random-string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
```

If the API runs in Docker and `.dockerignore` excludes `.env`, give the service `env_file: [.env]` in `docker-compose.yml`.

### 8.2 `app/core/security.py`

```python
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.enums import Role


password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(user_id: int, role: Role) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role.value,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }

    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(
    user_id: int,
    token_id: uuid.UUID,
    family_id: uuid.UUID,
    expires_at: datetime,
) -> str:
    payload = {
        "sub": str(user_id),
        "jti": str(token_id),
        "family_id": str(family_id),
        "type": "refresh",
        "iat": datetime.now(UTC),
        "exp": expires_at,
    }

    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def hash_token(token: str) -> str:
    # A fast hash is enough here: the token is long and random, so it cannot be
    # guessed the way a human password can, and hashing must stay deterministic
    # so the same token always produces the same stored value.
    return hashlib.sha256(token.encode()).hexdigest()


def decode_access_token(token: str) -> dict:
    # Raises jwt.InvalidTokenError (or its subclass jwt.ExpiredSignatureError)
    # when the signature, expiry, or required claims are wrong.
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "type", "exp"]},
    )

    if payload["type"] != "access":
        raise jwt.InvalidTokenError("Token is not an access token")

    return payload


def decode_refresh_token(token: str) -> dict:
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "jti", "family_id", "type", "exp"]},
    )

    if payload["type"] != "refresh":
        raise jwt.InvalidTokenError("Token is not a refresh token")

    return payload
```

### 8.3 `app/core/exceptions.py`

If the project already has an error base class, add the `code` field to it rather than creating a second hierarchy. Register the handler in `main.py`.

```python
from enum import StrEnum

from fastapi import Request
from fastapi.responses import JSONResponse


class AuthErrorCode(StrEnum):
    """Machine-readable reasons for 401/403 responses. Clients branch on these, never on text."""

    NOT_AUTHENTICATED = "NOT_AUTHENTICATED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    ACCESS_TOKEN_EXPIRED = "ACCESS_TOKEN_EXPIRED"
    INVALID_TOKEN = "INVALID_TOKEN"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    SESSION_LOGGED_OUT = "SESSION_LOGGED_OUT"
    SESSION_REVOKED_SUSPICIOUS = "SESSION_REVOKED_SUSPICIOUS"
    FORBIDDEN = "FORBIDDEN"


class AppError(Exception):
    status_code = 500

    def __init__(self, detail: str, code: str | None = None) -> None:
        self.detail = detail
        self.code = code
        super().__init__(detail)


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class UnauthorizedError(AppError):
    status_code = 401


class ForbiddenError(AppError):
    status_code = 403


async def app_exception_handler(request: Request, exc: AppError) -> JSONResponse:
    content = {"detail": exc.detail}

    if exc.code is not None:
        content["code"] = exc.code

    return JSONResponse(status_code=exc.status_code, content=content)
```

### 8.4 `app/core/dependencies.py`

```python
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role
from app.core.exceptions import AuthErrorCode, ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.users.models import User


# Reads "Authorization: Bearer <token>" and adds the Authorize button to Swagger.
# auto_error=False lets get_current_user raise our own 401 when the header is missing.
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise UnauthorizedError("Not authenticated", AuthErrorCode.NOT_AUTHENTICATED)

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        # The client should call /auth/refresh and retry the request once.
        raise UnauthorizedError("Access token has expired", AuthErrorCode.ACCESS_TOKEN_EXPIRED)
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid access token", AuthErrorCode.INVALID_TOKEN)

    # Load the user from the database on every request, so a deleted user
    # is rejected and the role always comes from the database, not the token.
    user = db.get(User, int(payload["sub"]))

    if user is None:
        raise UnauthorizedError("User no longer exists", AuthErrorCode.USER_NOT_FOUND)

    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in (Role.SUPERADMIN, Role.ADMIN):
        raise ForbiddenError("Staff access required", AuthErrorCode.FORBIDDEN)

    return current_user


def require_superadmin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != Role.SUPERADMIN:
        raise ForbiddenError("Superadmin access required", AuthErrorCode.FORBIDDEN)

    return current_user
```

### 8.5 `app/modules/auth/models.py`

```python
import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class RevokeReason(StrEnum):
    """Why a login session ended. Stored on every revoked row of the family."""

    LOGOUT = "logout"
    REUSE_DETECTED = "reuse_detected"


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (
        CheckConstraint(
            "revoked_reason IN ('logout', 'reuse_detected')",
            name="ck_refresh_tokens_revoked_reason_valid",
        ),
        # A reason exists exactly when the row is revoked.
        CheckConstraint(
            "(revoked_at IS NULL) = (revoked_reason IS NULL)",
            name="ck_refresh_tokens_revoked_reason_with_revoked_at",
        ),
    )

    # The same UUID is placed in the refresh JWT as its "jti" claim.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Every token created from one login shares the same family_id.
    family_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    # SHA-256 hex digest of the full refresh JWT; the raw token is never stored.
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Set when this token is exchanged for a new one (rotation).
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set on every row of the family when the session ends, together with the reason.
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_reason: Mapped[str | None] = mapped_column(String(32))
    replaced_by_token_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("refresh_tokens.id", ondelete="SET NULL"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship(
        back_populates="refresh_tokens",
    )
```

If the project's `Base.metadata` uses a naming convention for check constraints, give the constraints short names and let the convention expand them. Then use the same final names in the migration.

### 8.6 Migration, for a new project (the table does not exist yet)

Autogenerate first, then compare against this and **add the two `CheckConstraint`s by hand**:

```python
"""Create the refresh_tokens table.

Revision ID: 20261026_01
Revises: 20261025_01
Create Date: 2026-10-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261026_01"
down_revision: str | Sequence[str] | None = "20261025_01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_reason", sa.String(length=32), nullable=True),
        sa.Column("replaced_by_token_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["replaced_by_token_id"],
            ["refresh_tokens.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
        # Autogenerate does not detect check constraints; they are written by hand.
        sa.CheckConstraint(
            "revoked_reason IN ('logout', 'reuse_detected')",
            name="ck_refresh_tokens_revoked_reason_valid",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL) = (revoked_reason IS NULL)",
            name="ck_refresh_tokens_revoked_reason_with_revoked_at",
        ),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])


def downgrade() -> None:
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
```

### 8.7 Migration, for a project that already has `refresh_tokens` without `revoked_reason`

```python
"""Add revoked_reason to refresh_tokens.

Revision ID: <new_revision>
Revises: <revision that created refresh_tokens>
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "<new_revision>"
down_revision: str | Sequence[str] | None = "<revision that created refresh_tokens>"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "refresh_tokens",
        sa.Column("revoked_reason", sa.String(length=32), nullable=True),
    )
    # Rows revoked before this column existed: their real reason is unknown,
    # so record the harmless one. Must run before the constraints are added.
    op.execute(
        "UPDATE refresh_tokens SET revoked_reason = 'logout' "
        "WHERE revoked_at IS NOT NULL"
    )
    # Autogenerate does not detect check constraints; they are written by hand.
    op.create_check_constraint(
        "ck_refresh_tokens_revoked_reason_valid",
        "refresh_tokens",
        "revoked_reason IN ('logout', 'reuse_detected')",
    )
    op.create_check_constraint(
        "ck_refresh_tokens_revoked_reason_with_revoked_at",
        "refresh_tokens",
        "(revoked_at IS NULL) = (revoked_reason IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_refresh_tokens_revoked_reason_with_revoked_at",
        "refresh_tokens",
        type_="check",
    )
    op.drop_constraint(
        "ck_refresh_tokens_revoked_reason_valid",
        "refresh_tokens",
        type_="check",
    )
    op.drop_column("refresh_tokens", "revoked_reason")
```

### 8.8 `app/modules/auth/schemas.py`

```python
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
```

### 8.9 `app/modules/auth/service.py`

```python
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AuthErrorCode, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_token,
    verify_password,
)
from app.modules.auth.models import RefreshToken, RevokeReason
from app.modules.auth.schemas import LoginRequest, RefreshTokenRequest, TokenResponse
from app.modules.users.models import User


def issue_refresh_token(
    user_id: int,
    family_id: uuid.UUID,
    db: Session,
) -> tuple[str, uuid.UUID]:
    """Create a refresh JWT and add its hashed row to the session.

    Returns the raw token (for the client) and its row ID. The caller commits,
    so the row is saved in the same transaction as whatever else the caller
    is doing.
    """
    token_id = uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    refresh_token = create_refresh_token(user_id, token_id, family_id, expires_at)

    db.add(
        RefreshToken(
            id=token_id,
            user_id=user_id,
            family_id=family_id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
    )

    return refresh_token, token_id


def get_refresh_token_row(refresh_token: str, db: Session) -> RefreshToken:
    """Verify a refresh JWT and return its database row, locked for this transaction."""
    try:
        payload = decode_refresh_token(refresh_token)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError(
            "Session has expired; please log in again",
            AuthErrorCode.SESSION_EXPIRED,
        )
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid refresh token", AuthErrorCode.INVALID_TOKEN)

    # SELECT ... FOR UPDATE: a second request for the same row waits here
    # until this transaction commits, and then sees the updated row.
    token_row = (
        db.query(RefreshToken)
        .filter(RefreshToken.id == uuid.UUID(payload["jti"]))
        .with_for_update()
        .first()
    )

    if token_row is None or token_row.token_hash != hash_token(refresh_token):
        raise UnauthorizedError("Invalid refresh token", AuthErrorCode.INVALID_TOKEN)

    return token_row


def revoke_family(family_id: uuid.UUID, reason: RevokeReason, db: Session) -> None:
    """Revoke every not-yet-revoked token from one login session. The caller commits.

    Rows that are already revoked keep their original reason, so a later logout
    cannot hide an earlier theft alarm.
    """
    db.query(RefreshToken).filter(
        RefreshToken.family_id == family_id,
        RefreshToken.revoked_at.is_(None),
    ).update(
        {
            RefreshToken.revoked_at: datetime.now(UTC),
            RefreshToken.revoked_reason: reason,
        }
    )


def session_ended_error(reason: str | None) -> UnauthorizedError:
    """Build the 401 that tells the client why its session ended."""
    if reason == RevokeReason.REUSE_DETECTED:
        return UnauthorizedError(
            "Session was ended because its refresh token was used more than once; "
            "please log in again",
            AuthErrorCode.SESSION_REVOKED_SUSPICIOUS,
        )

    return UnauthorizedError(
        "Session was logged out; please log in again",
        AuthErrorCode.SESSION_LOGGED_OUT,
    )


def login(login_data: LoginRequest, db: Session) -> TokenResponse:
    normalized_email = str(login_data.email).lower()
    user = db.query(User).filter(User.email == normalized_email).first()

    # Same error for unknown email and wrong password, so the response
    # does not reveal which emails exist.
    if user is None or not verify_password(login_data.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password", AuthErrorCode.INVALID_CREDENTIALS)

    # Every login starts a new family: one chain of refresh tokens per session.
    family_id = uuid.uuid4()
    refresh_token, _ = issue_refresh_token(user.id, family_id, db)
    db.commit()

    access_token = create_access_token(user.id, user.role)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def refresh(refresh_data: RefreshTokenRequest, db: Session) -> TokenResponse:
    token_row = get_refresh_token_row(refresh_data.refresh_token, db)

    if token_row.revoked_at is not None:
        # The session already ended earlier. Report why; change nothing.
        raise session_ended_error(token_row.revoked_reason)

    if token_row.used_at is not None:
        # Reuse: a correct client never sends a token twice, so two parties may
        # hold this session. End the whole session for both of them.
        revoke_family(token_row.family_id, RevokeReason.REUSE_DETECTED, db)
        # Commit before raising: on an error get_db() closes the session, which
        # would roll back the revocation.
        db.commit()
        raise session_ended_error(RevokeReason.REUSE_DETECTED)

    now = datetime.now(UTC)

    if token_row.expires_at <= now:
        raise UnauthorizedError(
            "Session has expired; please log in again",
            AuthErrorCode.SESSION_EXPIRED,
        )

    # Rotate. The replacement joins the same family.
    new_refresh_token, new_token_id = issue_refresh_token(
        token_row.user_id,
        token_row.family_id,
        db,
    )
    # Insert the new row before the old row points at it with a foreign key.
    db.flush()

    token_row.used_at = now
    token_row.replaced_by_token_id = new_token_id

    # One commit: old token marked used and new token saved, together or not at all.
    db.commit()

    access_token = create_access_token(token_row.user.id, token_row.user.role)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh_token)


def logout(logout_data: RefreshTokenRequest, db: Session) -> None:
    token_row = get_refresh_token_row(logout_data.refresh_token, db)

    # Revoking an already-revoked family changes nothing, so repeating logout is safe.
    revoke_family(token_row.family_id, RevokeReason.LOGOUT, db)
    db.commit()
```

### 8.10 `app/modules/auth/router.py`

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.modules.auth.schemas import LoginRequest, RefreshTokenRequest, TokenResponse
from app.modules.auth.service import login, logout, refresh
from app.modules.users.models import User
from app.modules.users.schemas import UserResponse


router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
def login_user(
    login_data: LoginRequest,
    db: Session = Depends(get_db),
):
    return login(login_data, db)


@router.post("/refresh", response_model=TokenResponse)
def refresh_access_token(
    refresh_data: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    return refresh(refresh_data, db)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_user(
    logout_data: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    logout(logout_data, db)


@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(get_current_user),
):
    return current_user
```

### 8.11 Wiring

```python
# main.py
from app.core.exceptions import AppError, app_exception_handler
from app.modules.auth.router import router as auth_router

app.add_exception_handler(AppError, app_exception_handler)
app.include_router(auth_router)
```

```python
# alembic/env.py: make autogenerate see the table
from app.modules.auth import models as auth_models  # noqa: F401
```

Protecting a route:

```python
@router.get("/admin/things")
def list_things(current_user: User = Depends(require_admin)): ...

# or protect every route of a router at once:
router = APIRouter(prefix="/admin", dependencies=[Depends(require_superadmin)])
```

---

## 9. Two details that look optional and are not

**`db.flush()` before setting `replaced_by_token_id`.** SQLAlchemy's unit of work can emit the `UPDATE` of the old row before the `INSERT` of the new one. If it does, the self-referencing foreign key fails. Flushing the new row first fixes the order.

**`db.commit()` before `raise` on reuse.** The request-scoped session (`get_db`) closes without committing when an exception escapes, which rolls back everything. Without the explicit commit, the alarm fires but the revocation is never saved, so the stolen token keeps working.

---

## 10. Concurrency model

`get_refresh_token_row` takes a row lock (`SELECT … FOR UPDATE`). When two requests present the same token at the same time:

1. Request A locks the row, rotates, and commits. That releases the lock.
2. Request B was waiting on the lock. It now reads the committed row, sees `used_at` set, and treats it as reuse. It revokes the family and gets `SESSION_REVOKED_SUSPICIOUS`.

This is correct for theft. It also means **a legitimate client that refreshes twice in parallel will sign itself out with a security warning.** Section 12 requires clients to prevent that.

---

## 11. Adapting to the host project

- **Follow the project's structure, naming, and comment style.** Read 2–3 existing modules first. Put files where the project puts things.
- **Async SQLAlchemy:** the same logic applies with `await db.execute(select(RefreshToken).where(...).with_for_update())`, `await db.flush()`, `await db.commit()`, and `update(...)` statements. Keep every invariant.
- **UUID user ids:** change `int(payload["sub"])` to `uuid.UUID(payload["sub"])` and change the FK column type.
- **No roles:** drop `role` from the access token and the `require_*` dependencies. Keep everything else.
- **Different role names:** keep "role comes from the DB"; adjust the checks.
- **An existing error system** (e.g. `HTTPException` everywhere): return `{"detail": ..., "code": ...}` by whatever mechanism the project uses. The body shape is the contract, not the class.
- **Existing login/user code:** reuse the project's user model and password hashing if they already meet invariant 1. Do not create a second user table.
- **Non-PostgreSQL databases:** `FOR UPDATE` and CHECK constraints must still work. SQLite ignores `FOR UPDATE`, so it is fine for unit tests but not for verifying concurrency.

---

## 12. Client contract (for the frontend, or whoever writes it)

Include this section in your handoff to whoever builds the client.

1. **Single-flight refresh.** Keep one in-flight refresh promise. If several requests get `ACCESS_TOKEN_EXPIRED` at once, they all await the **same** refresh call, then retry. Across browser tabs, share tokens and the refresh lock (for example with `BroadcastChannel` or the Web Locks API). Without this, a parallel refresh is indistinguishable from theft and the user gets the security warning.
2. **Replace both tokens** after every successful refresh. The old refresh token is dead.
3. **Retry the original request once** after refreshing. If it fails again, do not loop.
4. **On a refresh failure**, clear both tokens and route to login, carrying the `code` (for example `/login?reason=SESSION_REVOKED_SUSPICIOUS`). Then show the matching message from section 6 exactly once.
5. **On logout**, clear local tokens **whatever the response** (204, 401, or a network error), then call `/auth/logout` so the server revokes the family.
6. **Storage:**
   - Web: keep the access token in memory. For the refresh token, prefer an httpOnly cookie (section 15 extension); otherwise use the most protected storage available, and treat XSS as the main risk.
   - Mobile: use the platform's secure storage.

---

## 13. Implementation order

Build in slices. After each slice, run its checks and show the human the result before continuing.

| Slice | Build | Verify |
|---|---|---|
| 1 | Config, `security.py`, `exceptions.py` (with codes), schemas, `POST /auth/login` | Wrong password and unknown email give the same 401 `INVALID_CREDENTIALS`; a correct login returns 200 with tokens; the app fails to start without `JWT_SECRET_KEY`. |
| 2 | `get_current_user`, `require_*`, `GET /auth/me` | No token → `NOT_AUTHENTICATED`; tampered, wrong-secret, `alg=none`, or refresh token used as access → `INVALID_TOKEN`; expired → `ACCESS_TOKEN_EXPIRED`; deleted user → `USER_NOT_FOUND`; lower role → 403 `FORBIDDEN`; a forged `role` claim does not raise privileges. |
| 3 | `RefreshToken` model, migration (review it, then run upgrade → downgrade → upgrade on a **disposable DB**, then `alembic check`), store a refresh row on login | One row per login; `token_hash` is 64 hex characters and is not the raw token; CHECK constraints reject a bad reason and a reason without `revoked_at`. |
| 4 | `POST /auth/refresh` with rotation and locking | The new token differs and stays in the same family; the old row has `used_at` + `replaced_by_token_id`; 10 concurrent refreshes of one token → exactly 1 success. |
| 5 | Reuse detection, `revoke_family` with reason, `POST /auth/logout` | All of the section 14 session checks. |
| 6 | End-to-end on the running app, Swagger walkthrough, final report | Section 14 in full. |

---

## 14. Verification checklist (all must pass)

Write these as automated tests in the project's test style (pytest + `TestClient` against a disposable PostgreSQL database). Each line is one assertion.

**Login and access**
- [ ] Wrong password → 401 `INVALID_CREDENTIALS`; unknown email → the same status, detail, and code
- [ ] An uppercase email logs in
- [ ] Access token `exp - iat` = configured minutes; the payload has no email or password
- [ ] `/auth/me`: no token → `NOT_AUTHENTICATED`; valid → 200 without `password_hash`
- [ ] Tampered payload, wrong secret, `alg=none`, refresh-as-access → 401 `INVALID_TOKEN`
- [ ] Expired access token → `ACCESS_TOKEN_EXPIRED`; valid token for a deleted user → `USER_NOT_FOUND`
- [ ] Admin on a superadmin route → 403 `FORBIDDEN`
- [ ] Success responses contain no `code` field

**Refresh and sessions**
- [ ] An access token sent to `/auth/refresh` → `INVALID_TOKEN`; a token with an expired `exp` → `SESSION_EXPIRED`
- [ ] A rotation chain of 3 works, and no row is revoked
- [ ] Logout → 204; logout again → 204
- [ ] After logout: the current token → `SESSION_LOGGED_OUT`, **and an older used token → `SESSION_LOGGED_OUT` (no false alarm)**
- [ ] Theft, attacker first: the user's old token → `SESSION_REVOKED_SUSPICIOUS`; the attacker's new token → `SESSION_REVOKED_SUSPICIOUS`
- [ ] Theft, user first: the attacker replays the old token → `SESSION_REVOKED_SUSPICIOUS`; **the user's current token → `SESSION_REVOKED_SUSPICIOUS`**
- [ ] Logout after an alarm → 204, and the stored reason stays `reuse_detected`
- [ ] An alarm in session A does not affect session B of the same user
- [ ] 10 concurrent refreshes of one token → exactly one 200, the rest `SESSION_REVOKED_SUSPICIOUS`
- [ ] No row where `(revoked_at IS NULL) <> (revoked_reason IS NULL)`

**Schema**
- [ ] `alembic upgrade head`, `downgrade -1`, `upgrade head` succeed on a disposable DB
- [ ] `alembic check` reports no drift

---

## 15. Known limitations and optional extensions

Do **not** build these unless the human asks for them. Do mention them in your report.

| Limitation | Optional extension |
|---|---|
| An access token keeps working ≤15 min after logout or an alarm (it is stateless). | Put the `family_id` in the access token as `sid` and check in `get_current_user` that the family is not revoked (one indexed query per request). Or add a `token_version` column to `users` that is checked against a token claim. |
| Two parallel refreshes from one legitimate client trigger the alarm. | The client single-flight rule (section 12). Server-side option: a short grace window (for example 10 s after `used_at`, while the family is not revoked) that refuses the request with a soft code instead of revoking the family. This weakens detection slightly. |
| Narrow race: if an old token is replayed at the exact moment the current token is rotating, the family revoke can miss the row that is being inserted. | Lock the family (for example `pg_advisory_xact_lock` on `family_id`) during refresh. |
| No user notification outside the app. | Email the user when `reuse_detected` happens (after the commit, preferably via a background task). |
| Refresh token in the response body. | Deliver it as an `HttpOnly; Secure; SameSite=Strict` cookie scoped to `/auth`, and add CSRF protection for cookie-authenticated endpoints. |
| No "log out everywhere" / password-change revocation. | Revoke all of the user's families. Add `logout_all` and `password_changed` to `RevokeReason` **and** to the CHECK constraint (new migration), and map them to codes. |
| No brute-force protection. | Rate-limit `/auth/login` per IP and per email. Optionally verify against a dummy hash for unknown emails, so their response time matches a real check. |
| Expired rows accumulate. | A periodic job that deletes rows past `expires_at`. |

---

## 16. Things you must not do

- Store the raw refresh token, or log any token or password.
- Authorize from the token's `role` claim.
- Call `jwt.decode` without `algorithms=[...]`, or with `verify_signature=False` in app code.
- Give a default value to `jwt_secret_key`, or put a real secret in a tracked file.
- Return different login errors for an unknown email and a wrong password.
- Raise on reuse without committing the revocation first.
- Overwrite an existing `revoked_reason`.
- Treat a token from an already-revoked family as a new theft. Report the stored reason instead.
- Use `create_all()` instead of a migration, or apply a migration you have not read.
- Add dependencies without announcing them.
- Run destructive git commands. Commit only when the human asks.

---

## 17. Final report to the human

When done, report:

1. Files created or changed, with one line each on why.
2. Dependencies added.
3. New environment variables and where the real values go.
4. Deviations from this skill, and why.
5. The verification checklist (section 14), with the observed result per line. Do not mark anything as checked that you did not actually run.
6. Swagger walkthrough: log in → paste the access token into **Authorize** → `/auth/me` → refresh → replay the old refresh token (expect `SESSION_REVOKED_SUSPICIOUS`) → log in again → log out → refresh (expect `SESSION_LOGGED_OUT`).
7. The limitations from section 15 that apply.
