import sqlite3
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Self

SQLParameters = Sequence[Any] | Mapping[str, Any]


class Database:
    def __init__(
        self,
        path: str | Path = ":memory:",
        timeout: float = 5.0,
    ) -> None:
        self.path = str(path)
        self.timeout = timeout

        self._connection: sqlite3.Connection | None = None
        self._lock = threading.RLock()
        self._transaction_depth = 0

    @property
    def connection(self) -> sqlite3.Connection:
        with self._lock:
            if self._connection is None:
                if self.path != ":memory:":
                    database_path = Path(self.path).expanduser().resolve()
                    database_path.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )
                    self.path = str(database_path)

                self._connection = sqlite3.connect(
                    self.path,
                    timeout=self.timeout,
                    check_same_thread=False,
                    isolation_level=None,
                )

                self._connection.row_factory = sqlite3.Row
                self._connection.execute("PRAGMA foreign_keys = ON")

            return self._connection

    def execute(
        self,
        query: str,
        parameters: SQLParameters = (),
    ) -> sqlite3.Cursor:
        with self._lock:
            return self.connection.execute(query, parameters)

    def executemany(
        self,
        query: str,
        parameters: Sequence[SQLParameters],
    ) -> sqlite3.Cursor:
        with self._lock:
            return self.connection.executemany(query, parameters)

    def fetch_one(
        self,
        query: str,
        parameters: SQLParameters = (),
    ) -> dict[str, Any] | None:
        with self._lock:
            row = self.connection.execute(query, parameters).fetchone()
            return dict(row) if row is not None else None

    def fetch_all(
        self,
        query: str,
        parameters: SQLParameters = (),
    ) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.connection.execute(query, parameters).fetchall()
            return [dict(row) for row in rows]

    def scalar(
        self,
        query: str,
        parameters: SQLParameters = (),
    ) -> Any:
        with self._lock:
            row = self.connection.execute(query, parameters).fetchone()
            return row[0] if row is not None else None

    @contextmanager
    def transaction(self) -> Iterator["Database"]:
        with self._lock:
            connection = self.connection
            depth = self._transaction_depth
            savepoint = f"izanagi_sp_{depth}"

            if depth == 0:
                connection.execute("BEGIN")
            else:
                connection.execute(f"SAVEPOINT {savepoint}")

            self._transaction_depth += 1

            try:
                yield self

            except BaseException:
                self._transaction_depth -= 1

                if depth == 0:
                    connection.rollback()
                else:
                    connection.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                    connection.execute(f"RELEASE SAVEPOINT {savepoint}")

                raise

            else:
                self._transaction_depth -= 1

                if depth == 0:
                    connection.commit()
                else:
                    connection.execute(f"RELEASE SAVEPOINT {savepoint}")

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None
                self._transaction_depth = 0

    def __enter__(self) -> Self:
        _ = self.connection
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
