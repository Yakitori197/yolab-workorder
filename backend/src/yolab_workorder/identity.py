import os
from hashlib import sha256
from importlib.resources import files
from secrets import token_urlsafe
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import Connection, text

Role = Literal["admin", "supervisor", "operator", "inspector"]
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$"
    ),
]
Secret = Annotated[str, StringConstraints(min_length=1, max_length=128)]
hasher = PasswordHasher()
dummy = hasher.hash(token_urlsafe(32))
common = {
    "password1234",
    "123456789012",
    "qwertyuiop12",
    "administrator",
    "password123456",
    "1234567890123456",
    "abcdefghijkl",
    "letmein123456",
}


blocked = frozenset(
    files(__package__)
    .joinpath("blocked.sha256")
    .read_text(encoding="ascii")
    .splitlines()
)


def weak(password: str, company: str, login: str) -> bool:
    folded = password.casefold()
    return (
        folded in common
        or digest(folded) in blocked
        or company.casefold() in folded
        or login.casefold() in folded
    )


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Form):
    company: Code
    login: Code
    password: Secret


class Account(Form):
    login: Code
    role: Role


class Access(Form):
    role: Role
    active: bool


class Change(Form):
    current: Secret | None = None
    password: Secret


def production():
    if os.getenv("APP_ENV") in {"test", "development", "demo"}:
        return False
    if os.getenv("DEMO_MODE") == "1":
        raise RuntimeError("Demo forbidden in production")
    return True


def digest(value: str):
    return sha256(value.encode()).hexdigest()


def verify(encoded: str, password: str):
    try:
        return hasher.verify(encoded, password)
    except VerifyMismatchError:
        return False


def scope(c: Connection, tenant: object):
    c.execute(
        text("select set_config('wo.tenant',:tenant,true)"), {"tenant": str(tenant)}
    )


def create_user(c: Connection, tenant: object, account: Account, *, seed: bool = False):
    password = token_urlsafe(24)
    c.execute(
        text("""insert into users(tenant_id,login,role,password_hash,must_change_password,temporary_expires_at)
    values(:tenant,:login,:role,:hash,:temp,case when :temp then now()+interval '15 minutes' end)"""),
        dict(
            tenant=tenant,
            **account.model_dump(),
            hash=hasher.hash(password),
            temp=not seed,
        ),
    )
    return password
