import os
from datetime import UTC, datetime, timedelta
from hashlib import scrypt, sha256
from secrets import compare_digest, token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api_errors import ApiError
from database import get_db, get_engine
from models import Account, DeviceSession

router = APIRouter()
Database = Annotated[Session, Depends(get_db)]
Bearer = Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
]
ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL = timedelta(days=30)


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class LoginInput(InputModel):
    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=12, max_length=128)


class RegisterInput(LoginInput):
    handle: str = Field(pattern=r"^[a-z0-9_]{3,30}$")
    display_name: str = Field(min_length=1, max_length=40, pattern=r"\S")


class RefreshInput(InputModel):
    refresh_token: SecretStr = Field(min_length=1, max_length=4096)


class AccountOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    handle: str
    display_name: str


class SessionOutput(BaseModel):
    account: AccountOutput
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int = int(ACCESS_TTL.total_seconds())
    refresh_token: str


def derive_password(password: SecretStr, salt: bytes) -> bytes:
    return scrypt(
        password.get_secret_value().encode(),
        salt=salt,
        n=2**15,
        r=8,
        p=3,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )


def digest_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def unauthorized() -> ApiError:
    return ApiError(
        401,
        "unauthorized",
        "認証情報を確認してください。",
        **{"WWW-Authenticate": "Bearer"},
    )


def issue_tokens(account: Account, device: DeviceSession) -> SessionOutput:
    access = token_urlsafe(32)
    refresh = token_urlsafe(32)
    now = datetime.now(UTC)
    device.access_digest = digest_token(access)
    device.refresh_digest = digest_token(refresh)
    device.access_expires_at = now + ACCESS_TTL
    device.refresh_expires_at = now + REFRESH_TTL
    return SessionOutput(
        account=AccountOutput.model_validate(account),
        access_token=access,
        refresh_token=refresh,
    )


def current_account(credentials: Bearer) -> AccountOutput:
    if credentials is None:
        raise unauthorized()
    # Release the database connection before a protected route calls Google.
    with Session(get_engine()) as db:
        account = db.scalar(
            select(Account)
            .join(DeviceSession, DeviceSession.account_id == Account.id)
            .where(
                DeviceSession.access_digest == digest_token(credentials.credentials),
                DeviceSession.access_expires_at > datetime.now(UTC),
            )
        )
        if account is None:
            raise unauthorized()
        return AccountOutput.model_validate(account)


CurrentAccount = Annotated[AccountOutput, Depends(current_account)]


@router.post("/auth/register", status_code=201, operation_id="registerAccount")
def register(body: RegisterInput, db: Database) -> SessionOutput:
    salt = os.urandom(16)
    account = Account(
        email=body.email.lower(),
        handle=body.handle,
        display_name=body.display_name,
        password_hash=f"{salt.hex()}:{derive_password(body.password, salt).hex()}",
    )
    db.add(account)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "conflict", "登録情報が既に使用されています。") from exc

    device = DeviceSession(account_id=account.id)
    result = issue_tokens(account, device)
    db.add(device)
    db.commit()
    return result


@router.post("/auth/login", operation_id="login")
def login(body: LoginInput, db: Database) -> SessionOutput:
    account = db.scalar(select(Account).where(Account.email == body.email.lower()))
    # Account lookup misses still perform the same password derivation.
    stored = account.password_hash if account else f"{'0' * 32}:{'0' * 64}"
    salt, expected = map(bytes.fromhex, stored.split(":"))
    if (
        not compare_digest(derive_password(body.password, salt), expected)
        or not account
    ):
        raise unauthorized()

    device = DeviceSession(account_id=account.id)
    result = issue_tokens(account, device)
    db.add(device)
    db.commit()
    return result


@router.post("/auth/refresh", operation_id="refreshSession")
def refresh_session(body: RefreshInput, db: Database) -> SessionOutput:
    device = db.scalar(
        select(DeviceSession)
        .where(
            DeviceSession.refresh_digest
            == digest_token(body.refresh_token.get_secret_value())
        )
        .with_for_update()
    )
    if device is None or device.refresh_expires_at <= datetime.now(UTC):
        raise unauthorized()

    account = db.get_one(Account, device.account_id)
    result = issue_tokens(account, device)
    db.commit()
    return result


@router.post("/auth/logout", status_code=204, operation_id="logout")
def logout(body: RefreshInput, db: Database) -> Response:
    db.execute(
        delete(DeviceSession).where(
            DeviceSession.refresh_digest
            == digest_token(body.refresh_token.get_secret_value())
        )
    )
    db.commit()
    return Response(status_code=204)


@router.get("/me", operation_id="getMyAccount")
def me(account: CurrentAccount) -> AccountOutput:
    return account
