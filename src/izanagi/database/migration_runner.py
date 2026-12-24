import importlib.util
from pathlib import Path
from types import ModuleType

from izanagi.database.connection import Database
from izanagi.database.migration import Migration


class MigrationRunner:
    TABLE_NAME = "izanagi_migrations"

    def __init__(
        self,
        database: Database,
        directory: str | Path,
    ) -> None:
        self.database = database
        self.directory = Path(directory).resolve()

    def _ensure_tracking_table(self) -> None:
        self.database.execute(
            f"""
            CREATE TABLE IF NOT EXISTS "{self.TABLE_NAME}" (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                migration TEXT NOT NULL UNIQUE,
                batch INTEGER NOT NULL,
                executed_at TEXT NOT NULL
            )
            """
        )

    def _migration_files(self) -> list[Path]:
        if not self.directory.exists():
            return []

        return sorted(path for path in self.directory.glob("*.py") if path.name != "__init__.py")

    @staticmethod
    def _load_module(path: Path) -> ModuleType:
        module_name = f"_izanagi_migration_{path.stem}"

        spec = importlib.util.spec_from_file_location(module_name, path)

        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load migration file: {path.name}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        return module

    def _load_migration(self, path: Path) -> Migration:
        module = self._load_module(path)

        migration_classes = [
            value
            for value in vars(module).values()
            if isinstance(value, type)
            and issubclass(value, Migration)
            and value is not Migration
            and value.__module__ == module.__name__
        ]

        if len(migration_classes) != 1:
            raise ValueError(f"Migration '{path.name}' must define exactly one Migration subclass.")

        return migration_classes[0](self.database)

    def _applied_migrations(self) -> dict[str, dict]:
        self._ensure_tracking_table()

        records = self.database.fetch_all(f'SELECT * FROM "{self.TABLE_NAME}"')

        return {record["migration"]: record for record in records}

    def migrate(self) -> list[str]:
        applied = self._applied_migrations()

        latest_batch = self.database.scalar(f'SELECT MAX(batch) FROM "{self.TABLE_NAME}"') or 0

        batch = latest_batch + 1
        executed: list[str] = []

        for path in self._migration_files():
            if path.name in applied:
                continue

            migration = self._load_migration(path)

            with self.database.transaction():
                migration.up()

                self.database.execute(
                    f"""
                    INSERT INTO "{self.TABLE_NAME}"
                    (migration, batch, executed_at)
                    VALUES (?, ?, datetime('now'))
                    """,
                    (path.name, batch),
                )

            executed.append(path.name)

        return executed

    def rollback(self) -> list[str]:
        applied = self._applied_migrations()

        if not applied:
            return []

        latest_batch = max(record["batch"] for record in applied.values())

        migrations = [
            path
            for path in self._migration_files()
            if (path.name in applied and applied[path.name]["batch"] == latest_batch)
        ]

        rolled_back: list[str] = []

        for path in reversed(migrations):
            migration = self._load_migration(path)

            with self.database.transaction():
                migration.down()

                self.database.execute(
                    f'DELETE FROM "{self.TABLE_NAME}" WHERE migration = ?',
                    (path.name,),
                )

            rolled_back.append(path.name)

        return rolled_back

    def reset(self) -> list[str]:
        """Rollback every applied migration, newest batch first."""
        rolled_back: list[str] = []

        while True:
            batch = self.rollback()

            if not batch:
                break

            rolled_back.extend(batch)

        return rolled_back

    def fresh(self) -> list[str]:
        """Drop all SQLite application tables and rerun every migration."""
        if self.database._transaction_depth != 0:
            raise RuntimeError("Cannot run migrate:fresh inside an active transaction.")

        connection = self.database.connection

        if connection.in_transaction:
            raise RuntimeError("Cannot run migrate:fresh inside an active SQLite transaction.")

        connection.execute("PRAGMA foreign_keys = OFF")

        try:
            with self.database.transaction():
                views = self.database.fetch_all(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'view'
                    AND name NOT LIKE 'sqlite_%'
                    """
                )

                for view in views:
                    name = view["name"].replace('"', '""')
                    self.database.execute(f'DROP VIEW IF EXISTS "{name}"')

                tables = self.database.fetch_all(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                    AND name NOT LIKE 'sqlite_%'
                    """
                )

                for table in tables:
                    name = table["name"].replace('"', '""')
                    self.database.execute(f'DROP TABLE IF EXISTS "{name}"')

        finally:
            connection.execute("PRAGMA foreign_keys = ON")

        return self.migrate()

    def status(self) -> list[dict]:
        applied = self._applied_migrations()
        results = []

        for path in self._migration_files():
            record = applied.get(path.name)

            results.append(
                {
                    "migration": path.name,
                    "status": "Ran" if record else "Pending",
                    "batch": record["batch"] if record else None,
                    "executed_at": (record["executed_at"] if record else None),
                }
            )

        return results
