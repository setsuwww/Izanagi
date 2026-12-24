import sqlite3

import pytest

from izanagi.auth import Auth
from izanagi.database import Database


@pytest.fixture
def database():
    db = Database()

    db.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    db.execute(
        """
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )

    yield db
    db.close()


@pytest.fixture
def auth(database):
    return Auth(database)


def test_register_user(auth):
    user = auth.register(
        "Administrator",
        "admin@example.com",
        "secret123",
    )

    assert user["name"] == "Administrator"
    assert user["email"] == "admin@example.com"
    assert "password_hash" not in user


def test_password_is_hashed(auth, database):
    auth.register("Admin", "admin@example.com", "secret123")

    stored = database.fetch_one(
        "SELECT password_hash FROM users WHERE email = ?",
        ("admin@example.com",),
    )

    assert stored["password_hash"] != "secret123"
    assert stored["password_hash"].startswith("pbkdf2_sha256$")


def test_login_returns_session(auth):
    auth.register("Admin", "admin@example.com", "secret123")

    result = auth.login("admin@example.com", "secret123")

    assert result is not None

    user, token = result

    assert user["email"] == "admin@example.com"
    assert token
    assert "password_hash" not in user


def test_login_rejects_wrong_password(auth):
    auth.register("Admin", "admin@example.com", "secret123")

    assert auth.login("admin@example.com", "wrongpass") is None


def test_login_rejects_unknown_user(auth):
    assert auth.login("unknown@example.com", "secret123") is None


def test_session_resolves_user(auth):
    auth.register("Admin", "admin@example.com", "secret123")

    user, token = auth.login("admin@example.com", "secret123")

    resolved = auth.get_user(token)

    assert resolved["id"] == user["id"]


def test_logout_revokes_session(auth):
    auth.register("Admin", "admin@example.com", "secret123")

    _, token = auth.login("admin@example.com", "secret123")

    auth.logout(token)

    assert auth.get_user(token) is None


def test_inactive_user_cannot_login(auth, database):
    auth.register("Admin", "admin@example.com", "secret123")

    database.execute(
        "UPDATE users SET is_active = 0 WHERE email = ?",
        ("admin@example.com",),
    )

    assert auth.login("admin@example.com", "secret123") is None


def test_password_requires_minimum_length(auth):
    with pytest.raises(ValueError):
        auth.register("Admin", "admin@example.com", "short")


def test_duplicate_email_is_rejected(auth):
    auth.register("Admin", "admin@example.com", "secret123")

    with pytest.raises(sqlite3.IntegrityError):
        auth.register("Another", "admin@example.com", "secret456")


def test_session_cookie_flags(auth):
    cookie = auth.session_cookie("example-token")

    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Path=/" in cookie


def test_clear_cookie(auth):
    cookie = auth.clear_cookie()

    assert "Max-Age=0" in cookie
    assert "HttpOnly" in cookie
