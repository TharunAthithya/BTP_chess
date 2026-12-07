"""Password accounts and revocable bearer sessions for the friends beta."""
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from settings import AUTH_DB_PATH

DB_PATH = AUTH_DB_PATH
router = APIRouter(prefix="/api/auth", tags=["Accounts"])
SESSION_SECONDS = 60 * 60 * 24 * 30


class AccountConnection(sqlite3.Connection):
    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10, factory=AccountConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("""CREATE TABLE IF NOT EXISTS accounts (
        id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash BLOB NOT NULL, salt BLOB NOT NULL, created_at INTEGER NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS auth_sessions (
        token_hash TEXT PRIMARY KEY, account_id TEXT NOT NULL, expires_at INTEGER NOT NULL,
        FOREIGN KEY(account_id) REFERENCES accounts(id))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS player_welcome (account_id TEXT PRIMARY KEY, experience TEXT NOT NULL, goal TEXT NOT NULL)""")
    return conn


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
    password: str = Field(min_length=10, max_length=128)


class SignupCredentials(Credentials):
    invite_code: str = Field(default="", max_length=200)


def session(conn, account):
    token = secrets.token_urlsafe(48)
    conn.execute("INSERT INTO auth_sessions VALUES (?, ?, ?)",
                 (hashlib.sha256(token.encode()).hexdigest(), account["id"], int(time.time()) + SESSION_SECONDS))
    conn.commit()
    return {"token": token, "user_id": account["id"], "username": account["username"]}


@router.post("/signup", status_code=201)
def signup(body: SignupCredentials):
    invite = os.environ.get("AURA_INVITE_CODE", "")
    if invite and not hmac.compare_digest(getattr(body, "invite_code", "").encode(), invite.encode()):
        raise HTTPException(403, "Enter the invitation code shared by the host.")
    salt = os.urandom(16)
    with connect() as conn:
        try:
            account_id = "u_" + uuid.uuid4().hex
            conn.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?)",
                         (account_id, body.username, hash_password(body.password, salt), salt, int(time.time())))
            return session(conn, {"id": account_id, "username": body.username})
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That username is already taken.")


@router.post("/login")
def login(body: Credentials):
    with connect() as conn:
        account = conn.execute("SELECT * FROM accounts WHERE username = ?", (body.username,)).fetchone()
        if not account or not hmac.compare_digest(hash_password(body.password, account["salt"]), account["password_hash"]):
            raise HTTPException(401, "Incorrect username or password.")
        return session(conn, account)


def resolve_token(token: str):
    if not token:
        return None
    with connect() as conn:
        row = conn.execute("""SELECT accounts.id, accounts.username FROM auth_sessions
            JOIN accounts ON accounts.id = auth_sessions.account_id
            WHERE token_hash = ? AND expires_at > ?""",
            (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone()
        return dict(row) if row else None


@router.get("/me")
def me(authorization: str = Header(default="")):
    account = resolve_token(authorization.removeprefix("Bearer ")) if authorization.startswith("Bearer ") else None
    if not account:
        raise HTTPException(401, "Please log in.")
    return {"user_id": account["id"], "username": account["username"]}


@router.post("/logout", status_code=204)
def logout(authorization: str = Header(default="")):
    if authorization.startswith("Bearer "):
        with connect() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?",
                         (hashlib.sha256(authorization[7:].encode()).hexdigest(),))
            conn.commit()


class WelcomePreferences(BaseModel):
    experience: Literal["new", "casual", "regular"]
    goal: Literal["fundamentals", "mistakes", "strategy"]


def welcome_account(authorization):
    account = resolve_token(authorization.removeprefix("Bearer ")) if authorization.startswith("Bearer ") else None
    if not account:
        raise HTTPException(401, "Please log in.")
    return account


def preferences_for(account_id):
    with connect() as conn:
        row = conn.execute("SELECT experience, goal FROM player_welcome WHERE account_id=?", (account_id,)).fetchone()
    return dict(row) if row else None


@router.get("/welcome")
def welcome(authorization: str = Header(default="")):
    account = welcome_account(authorization)
    return preferences_for(account["id"])


@router.post("/welcome")
def save_welcome(body: WelcomePreferences, authorization: str = Header(default="")):
    account = welcome_account(authorization)
    with connect() as conn:
        conn.execute("INSERT INTO player_welcome VALUES (?,?,?) ON CONFLICT(account_id) DO UPDATE SET experience=excluded.experience, goal=excluded.goal",
                     (account["id"], body.experience, body.goal))
    return body
