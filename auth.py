import json
import os
import sqlite3
import threading
from datetime import datetime, timezone, timedelta

import bcrypt
import jwt

_BASE = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR = os.environ.get("PRECIZ_DATA_DIR", _BASE)

JWT_SECRET = os.environ.get("JWT_SECRET", "preciz-dev-secret-change-in-production")
JWT_ALGO = "HS256"
JWT_EXPIRY_HOURS = 24

_local = threading.local()


def _get_db():
    if not hasattr(_local, "conn") or _local.conn is None:
        path = os.path.join(_DATA_DIR, "preciz.db")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        _local.conn = sqlite3.connect(path)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA journal_mode=WAL")
        _local.conn.execute("PRAGMA foreign_keys=ON")
        _init_schema(_local.conn)
    return _local.conn


def _init_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    _migrate_from_json(conn)


def _migrate_from_json(conn):
    json_path = os.path.join(_DATA_DIR, "users.json")
    if not os.path.exists(json_path):
        return
    with open(json_path) as f:
        data = json.load(f)
    for u in data.get("users", []):
        existing = conn.execute("SELECT username FROM users WHERE username = ?", (u["username"],)).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, ?, ?)",
                (u["username"], u["password"], u["role"], u.get("created_at", datetime.now(timezone.utc).isoformat())),
            )
    conn.commit()
    os.rename(json_path, json_path + ".bak")
    print(f"Migrated {len(data.get('users', []))} users from users.json to SQLite")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(username: str, role: str) -> str:
    payload = {
        "username": username,
        "role": role,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def verify_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.PyJWTError:
        return None


def register_user(username: str, password: str) -> tuple[dict | None, str | None]:
    db = _get_db()
    existing = db.execute("SELECT username FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        return None, "Username already exists"
    is_first = db.execute("SELECT COUNT(*) as cnt FROM users").fetchone()["cnt"] == 0
    role = "admin" if is_first else "user"
    now = datetime.now(timezone.utc).isoformat()
    db.execute(
        "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, ?, ?)",
        (username, hash_password(password), role, now),
    )
    db.commit()
    token = create_token(username, role)
    return {"token": token, "username": username, "role": role}, None


def authenticate_user(username: str, password: str) -> tuple[dict | None, str | None]:
    db = _get_db()
    row = db.execute("SELECT username, password, role FROM users WHERE username = ?", (username,)).fetchone()
    if row is None:
        return None, "User not found"
    if not verify_password(password, row["password"]):
        return None, "Invalid password"
    token = create_token(row["username"], row["role"])
    return {"token": token, "username": row["username"], "role": row["role"]}, None


def user_count() -> int:
    return _get_db().execute("SELECT COUNT(*) as cnt FROM users").fetchone()["cnt"]
