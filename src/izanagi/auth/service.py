import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from izanagi.database import Database


class Auth:
    ITERATIONS = 600_000

    def __init__(
        self,
        database: Database,
        session_lifetime_days: int = 7,
        cookie_name: str = "izanagi_session",
        secure_cookie: bool = False,
    ) -> None:
        if session_lifetime_days < 1:
            raise ValueError("Session lifetime must be at least one day.")

        self.database = database
        self.session_lifetime_days = session_lifetime_days
        self.cookie_name = cookie_name
        self.secure_cookie = secure_cookie

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    @classmethod
    def _hash_password(cls, password: str) -> str:
        if not isinstance(password, str) or len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")

        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            cls.ITERATIONS,
        )

        return f"pbkdf2_sha256${cls.ITERATIONS}${salt.hex()}${digest.hex()}"

    @staticmethod
    def _verify_password(password: str, encoded: str) -> bool:
        if not isinstance(password, str) or not isinstance(encoded, str):
            return False

        try:
            algorithm, iterations, salt_hex, expected_hex = encoded.split("$")

            if algorithm != "pbkdf2_sha256":
                return False

            iteration_count = int(iterations)

            if not 100_000 <= iteration_count <= 2_000_000:
                return False

            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(expected_hex)

            actual = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt,
                iteration_count,
            )

            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def register(
        self,
        name: str,
        email: str,
        password: str,
    ) -> dict[str, Any]:
        name = name.strip() if isinstance(name, str) else ""
        email = email.strip().lower() if isinstance(email, str) else ""

        if not name:
            raise ValueError("Name is required.")

        if not email or "@" not in email:
            raise ValueError("A valid email address is required.")

        password_hash = self._hash_password(password)
        now = self._now().isoformat()

        with self.database.transaction():
            cursor = self.database.execute(
                """
                INSERT INTO users (
                    name, email, password_hash, is_active,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, 1, ?, ?)
                """,
                (name, email, password_hash, now, now),
            )

            user = self.database.fetch_one(
                """
                SELECT id, name, email, is_active, created_at, updated_at
                FROM users
                WHERE id = ?
                """,
                (cursor.lastrowid,),
            )

        if user is None:
            raise RuntimeError("Failed to create user.")

        return user

    def login(
        self,
        email: str,
        password: str,
    ) -> tuple[dict[str, Any], str] | None:
        if not isinstance(email, str) or not isinstance(password, str):
            return None

        user = self.database.fetch_one(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        )

        if user is None:
            return None

        password_hash = user.get("password_hash")

        if not user.get("is_active") or not self._verify_password(
            password,
            password_hash or "",
        ):
            return None

        token = secrets.token_urlsafe(48)
        now = self._now()
        expires_at = (now + timedelta(days=self.session_lifetime_days)).isoformat()

        self.database.execute(
            """
            INSERT INTO sessions (user_id, token_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                user["id"],
                self._token_hash(token),
                expires_at,
                now.isoformat(),
            ),
        )

        safe_user = {key: value for key, value in user.items() if key != "password_hash"}

        return safe_user, token

    def get_user(self, token: str | None) -> dict[str, Any] | None:
        if not isinstance(token, str) or not token:
            return None

        session = self.database.fetch_one(
            """
            SELECT user_id, expires_at
            FROM sessions
            WHERE token_hash = ?
            """,
            (self._token_hash(token),),
        )

        if session is None:
            return None

        try:
            expires_at = datetime.fromisoformat(session["expires_at"])
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
        except (TypeError, ValueError):
            self.logout(token)
            return None

        if expires_at <= self._now():
            self.logout(token)
            return None

        return self.database.fetch_one(
            """
            SELECT id, name, email, is_active, created_at, updated_at
            FROM users
            WHERE id = ? AND is_active = 1
            """,
            (session["user_id"],),
        )

    def logout(self, token: str | None) -> None:
        if not isinstance(token, str) or not token:
            return

        self.database.execute(
            "DELETE FROM sessions WHERE token_hash = ?",
            (self._token_hash(token),),
        )

    def session_cookie(self, token: str) -> str:
        max_age = self.session_lifetime_days * 86400
        secure = "; Secure" if self.secure_cookie else ""

        return (
            f"{self.cookie_name}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}{secure}"
        )

    def clear_cookie(self) -> str:
        secure = "; Secure" if self.secure_cookie else ""

        return f"{self.cookie_name}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0{secure}"
