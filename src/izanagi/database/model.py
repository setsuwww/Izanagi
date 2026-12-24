import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from izanagi.database.connection import Database

_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class Model:
    table: str | None = None
    fillable: tuple[str, ...] = ()
    primary_key: str = "id"
    timestamps: bool = True

    def __init__(
        self,
        database: Database,
        *,
        table: str | None = None,
        fillable: Sequence[str] | None = None,
        primary_key: str | None = None,
        timestamps: bool | None = None,
    ) -> None:
        self.database = database

        self.table = table or self.table
        self.fillable = tuple(self.fillable if fillable is None else fillable)
        self.primary_key = primary_key or self.primary_key

        if timestamps is not None:
            self.timestamps = timestamps

        if not self.table:
            raise ValueError("Model table must be defined.")

        self._validate_identifier(self.table)
        self._validate_identifier(self.primary_key)

        for field in self.fillable:
            self._validate_identifier(field)

        if len(set(self.fillable)) != len(self.fillable):
            raise ValueError("Model fillable fields must be unique.")

        if self.primary_key in self.fillable:
            raise ValueError("Primary key cannot be included in fillable fields.")

    @staticmethod
    def _validate_identifier(identifier: str) -> None:
        if not isinstance(identifier, str):
            raise TypeError("SQL identifiers must be strings.")

        if not _IDENTIFIER_PATTERN.fullmatch(identifier):
            raise ValueError(f"Invalid SQL identifier: {identifier}")

    @staticmethod
    def _quote(identifier: str) -> str:
        return f'"{identifier}"'

    def _allowed_fields(self) -> set[str]:
        fields = {
            *self.fillable,
            self.primary_key,
        }

        if self.timestamps:
            fields.update({"created_at", "updated_at"})

        return fields

    def _validate_data(
        self,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(data, Mapping):
            raise TypeError("Model data must be a mapping.")

        payload = dict(data)

        for field in payload:
            self._validate_identifier(field)

            if field not in self.fillable:
                raise ValueError(f"Field '{field}' is not mass assignable.")

        return payload

    @staticmethod
    def _timestamp() -> str:
        return datetime.now(UTC).isoformat()

    def create(self, data: Mapping[str, Any]) -> dict[str, Any] | None:
        payload = self._validate_data(data)

        if self.timestamps:
            now = self._timestamp()
            payload["created_at"] = now
            payload["updated_at"] = now

        table = self._quote(self.table)

        if payload:
            columns = list(payload)
            quoted_columns = ", ".join(self._quote(column) for column in columns)
            placeholders = ", ".join("?" for _ in columns)

            query = f"INSERT INTO {table} ({quoted_columns}) VALUES ({placeholders})"

            cursor = self.database.execute(
                query,
                tuple(payload[column] for column in columns),
            )

        else:
            cursor = self.database.execute(f"INSERT INTO {table} DEFAULT VALUES")

        primary_value = payload.get(self.primary_key, cursor.lastrowid)

        return self.find(primary_value)

    def find(self, identifier: Any) -> dict[str, Any] | None:
        table = self._quote(self.table)
        primary_key = self._quote(self.primary_key)

        return self.database.fetch_one(
            f"SELECT * FROM {table} WHERE {primary_key} = ? LIMIT 1",
            (identifier,),
        )

    def all(self) -> list[dict[str, Any]]:
        table = self._quote(self.table)
        primary_key = self._quote(self.primary_key)

        return self.database.fetch_all(f"SELECT * FROM {table} ORDER BY {primary_key} ASC")

    def where(
        self,
        field: str,
        value: Any,
    ) -> list[dict[str, Any]]:
        self._validate_identifier(field)

        if field not in self._allowed_fields():
            raise ValueError(f"Unknown model field: {field}")

        table = self._quote(self.table)
        column = self._quote(field)

        return self.database.fetch_all(
            f"SELECT * FROM {table} WHERE {column} = ?",
            (value,),
        )

    def first_where(
        self,
        field: str,
        value: Any,
    ) -> dict[str, Any] | None:
        self._validate_identifier(field)

        if field not in self._allowed_fields():
            raise ValueError(f"Unknown model field: {field}")

        table = self._quote(self.table)
        column = self._quote(field)

        return self.database.fetch_one(
            f"SELECT * FROM {table} WHERE {column} = ? LIMIT 1",
            (value,),
        )

    def update(
        self,
        identifier: Any,
        data: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        payload = self._validate_data(data)

        if self.timestamps:
            payload["updated_at"] = self._timestamp()

        if not payload:
            return self.find(identifier)

        table = self._quote(self.table)
        primary_key = self._quote(self.primary_key)

        assignments = ", ".join(f"{self._quote(field)} = ?" for field in payload)

        values = [
            *payload.values(),
            identifier,
        ]

        self.database.execute(
            f"UPDATE {table} SET {assignments} WHERE {primary_key} = ?",
            values,
        )

        return self.find(identifier)

    def delete(self, identifier: Any) -> bool:
        table = self._quote(self.table)
        primary_key = self._quote(self.primary_key)

        cursor = self.database.execute(
            f"DELETE FROM {table} WHERE {primary_key} = ?",
            (identifier,),
        )

        return cursor.rowcount > 0

    def count(self) -> int:
        table = self._quote(self.table)

        result = self.database.scalar(f"SELECT COUNT(*) FROM {table}")

        return int(result or 0)

    def exists(self, identifier: Any) -> bool:
        return self.find(identifier) is not None
