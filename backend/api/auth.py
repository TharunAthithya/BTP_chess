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
    conn.execute("""CREATE TABLE IF NOT EXISTS recovery_codes (account_id TEXT PRIMARY KEY, code_hash TEXT NOT NULL)""")
    return conn


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
    password: str = Field(min_length=10, max_length=128)


class SignupCredentials(Credentials):
    invite_code: str = Field(default="", max_length=200)


CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O, 1/I/L


def code_hash(code: str) -> str:
    return hashlib.sha256("".join(c for c in code.upper() if c.isalnum()).encode()).hexdigest()


def new_recovery_code(conn, account_id):
    """A fresh one-use code. Only its hash is stored, so it can be shown just once."""
    code = "-".join("".join(secrets.choice(CODE_LETTERS) for _ in range(4)) for _ in range(5))
    conn.execute("INSERT OR REPLACE INTO recovery_codes VALUES (?, ?)", (account_id, code_hash(code)))
    return code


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
            code = new_recovery_code(conn, account_id)
            return {**session(conn, {"id": account_id, "username": body.username}), "recovery_code": code}
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That username is already taken.")


@router.post("/login")
def login(body: Credentials):
    with connect() as conn:
        account = conn.execute("SELECT * FROM accounts WHERE username = ?", (body.username,)).fetchone()
        if not account or not hmac.compare_digest(hash_password(body.password, account["salt"]), account["password_hash"]):
            raise HTTPException(401, "Incorrect username or password.")
        return session(conn, account)


class ResetRequest(Credentials):
    code: str = Field(min_length=10, max_length=60)


@router.post("/reset")
def reset_password(body: ResetRequest):
    """Set a new password with the recovery code. Every old session ends and the code is replaced."""
    with connect() as conn:
        account = conn.execute("SELECT accounts.*, code_hash FROM accounts LEFT JOIN recovery_codes ON account_id = id WHERE username = ?",
                               (body.username,)).fetchone()
        if not hmac.compare_digest((account["code_hash"] if account else None) or "", code_hash(body.code)):
            raise HTTPException(401, "That username and recovery code do not match.")
        salt = os.urandom(16)
        conn.execute("UPDATE accounts SET password_hash = ?, salt = ? WHERE id = ?", (hash_password(body.password, salt), salt, account["id"]))
        conn.execute("DELETE FROM auth_sessions WHERE account_id = ?", (account["id"],))
        code = new_recovery_code(conn, account["id"])
        return {**session(conn, account), "recovery_code": code}


class PasswordCheck(BaseModel):
    password: str = Field(max_length=128)


@router.post("/recovery-code")
def replace_recovery_code(body: PasswordCheck, authorization: str = Header(default="")):
    """A new code for a signed-in player, for example an account made before codes existed."""
    player = welcome_account(authorization)
    with connect() as conn:
        account = conn.execute("SELECT * FROM accounts WHERE id = ?", (player["id"],)).fetchone()
        if not hmac.compare_digest(hash_password(body.password, account["salt"]), account["password_hash"]):
            raise HTTPException(403, "That password is not right.")
        code = new_recovery_code(conn, account["id"])
        conn.commit()
        return {"recovery_code": code}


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
