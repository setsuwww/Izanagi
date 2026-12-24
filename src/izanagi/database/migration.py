from collections.abc import Mapping
from typing import Any

from izanagi.database.connection import Database


class Migration:
    def __init__(self, database: Database) -> None:
        self.database = database

    def up(self) -> None:
        raise NotImplementedError

    def down(self) -> None:
        raise NotImplementedError

    @staticmethod
    def _validate_identifier(identifier: str) -> None:
        if not isinstance(identifier, str):
            raise TypeError("SQL identifiers must be strings.")

        if not identifier or not (identifier[0].isalpha() or identifier[0] == "_"):
            raise ValueError(f"Invalid SQL identifier: {identifier}")

        if not all(char.isalnum() or char == "_" for char in identifier):
            raise ValueError(f"Invalid SQL identifier: {identifier}")

    @classmethod
    def _quote(cls, identifier: str) -> str:
        cls._validate_identifier(identifier)
        return f'"{identifier}"'

    def execute(
        self,
        query: str,
        parameters: tuple[Any, ...] | Mapping[str, Any] = (),
    ):
        return self.database.execute(query, parameters)

    def create_table(
        self,
        table: str,
        columns: Mapping[str, str],
        *,
        if_not_exists: bool = False,
        constraints: tuple[str, ...] = (),
    ) -> None:
        if not columns:
            raise ValueError("A table must have at least one column.")

        definitions = []

        for name, definition in columns.items():
            if not isinstance(definition, str) or not definition.strip():
                raise ValueError(f"Column '{name}' must have a non-empty SQL definition.")

            definitions.append(f"{self._quote(name)} {definition.strip()}")

        for constraint in constraints:
            if not isinstance(constraint, str) or not constraint.strip():
                raise ValueError("Table constraints must be non-empty strings.")

            definitions.append(constraint.strip())

        existence = "IF NOT EXISTS " if if_not_exists else ""
        column_sql = ", ".join(definitions)

        self.execute(f"CREATE TABLE {existence}{self._quote(table)} ({column_sql})")

    def drop_table(
        self,
        table: str,
        *,
        if_exists: bool = False,
    ) -> None:
        existence = "IF EXISTS " if if_exists else ""
        self.execute(f"DROP TABLE {existence}{self._quote(table)}")

    def add_column(
        self,
        table: str,
        column: str,
        definition: str,
    ) -> None:
        if not isinstance(definition, str) or not definition.strip():
            raise ValueError("Column definition cannot be empty.")

        self.execute(
            f"ALTER TABLE {self._quote(table)} "
            f"ADD COLUMN {self._quote(column)} {definition.strip()}"
        )
