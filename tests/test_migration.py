import sqlite3
import textwrap
from pathlib import Path

import pytest

from izanagi.database import Database, Migration, MigrationRunner


def write_migration(
    directory: Path,
    filename: str,
    class_name: str,
    up_code: str,
    down_code: str,
) -> None:
    formatted_up = textwrap.indent(
        textwrap.dedent(up_code).strip(),
        "        ",
    )

    formatted_down = textwrap.indent(
        textwrap.dedent(down_code).strip(),
        "        ",
    )

    content = (
        "from izanagi.database import Migration\n\n\n"
        f"class {class_name}(Migration):\n"
        "    def up(self):\n"
        f"{formatted_up}\n\n"
        "    def down(self):\n"
        f"{formatted_down}\n"
    )

    (directory / filename).write_text(content, encoding="utf-8")


@pytest.fixture
def database():
    db = Database()
    yield db
    db.close()


@pytest.fixture
def migration_directory(tmp_path):
    directory = tmp_path / "migrations"
    directory.mkdir()
    return directory


def test_migration_creates_table(database, migration_directory):
    write_migration(
        migration_directory,
        "001_create_posts.py",
        "CreatePosts",
        'self.create_table("posts", {"id": "INTEGER PRIMARY KEY", "title": "TEXT NOT NULL"})',
        'self.drop_table("posts")',
    )

    runner = MigrationRunner(database, migration_directory)

    executed = runner.migrate()

    assert executed == ["001_create_posts.py"]
    assert (
        database.scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'posts'"
        )
        == 1
    )


def test_migration_is_not_executed_twice(database, migration_directory):
    write_migration(
        migration_directory,
        "001_create_posts.py",
        "CreatePosts",
        'self.create_table("posts", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("posts")',
    )

    runner = MigrationRunner(database, migration_directory)

    assert len(runner.migrate()) == 1
    assert runner.migrate() == []


def test_migration_status(database, migration_directory):
    write_migration(
        migration_directory,
        "001_create_posts.py",
        "CreatePosts",
        'self.create_table("posts", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("posts")',
    )

    runner = MigrationRunner(database, migration_directory)

    status = runner.status()

    assert len(status) == 1
    assert status[0]["status"] == "Pending"
    assert status[0]["batch"] is None

    runner.migrate()

    status = runner.status()

    assert status[0]["status"] == "Ran"
    assert status[0]["batch"] == 1


def test_migration_rollback(database, migration_directory):
    write_migration(
        migration_directory,
        "001_create_posts.py",
        "CreatePosts",
        'self.create_table("posts", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("posts")',
    )

    runner = MigrationRunner(database, migration_directory)

    runner.migrate()

    rolled_back = runner.rollback()

    assert rolled_back == ["001_create_posts.py"]
    assert (
        database.scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'posts'"
        )
        == 0
    )


def test_rollback_only_latest_batch(database, migration_directory):
    write_migration(
        migration_directory,
        "001_create_posts.py",
        "CreatePosts",
        'self.create_table("posts", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("posts")',
    )

    runner = MigrationRunner(database, migration_directory)

    runner.migrate()

    write_migration(
        migration_directory,
        "002_create_comments.py",
        "CreateComments",
        'self.create_table("comments", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("comments")',
    )

    runner.migrate()

    rolled_back = runner.rollback()

    assert rolled_back == ["002_create_comments.py"]

    assert (
        database.scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'posts'"
        )
        == 1
    )

    assert (
        database.scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'comments'"
        )
        == 0
    )


def test_failed_migration_is_not_recorded(database, migration_directory):
    write_migration(
        migration_directory,
        "001_failed_migration.py",
        "FailedMigration",
        'self.execute("INVALID SQL")',
        "pass",
    )

    runner = MigrationRunner(database, migration_directory)

    with pytest.raises(sqlite3.OperationalError):
        runner.migrate()

    assert database.scalar('SELECT COUNT(*) FROM "izanagi_migrations"') == 0


def test_migration_create_table_rejects_empty_columns(database):
    migration = Migration(database)

    with pytest.raises(ValueError):
        migration.create_table("posts", {})


def test_migration_rejects_invalid_identifier(database):
    migration = Migration(database)

    with pytest.raises(ValueError):
        migration.drop_table("posts; DROP TABLE users")


def test_rollback_without_migrations(database, migration_directory):
    runner = MigrationRunner(database, migration_directory)

    assert runner.rollback() == []


def test_migrate_fresh_drops_related_tables(
    database,
    migration_directory,
):
    write_migration(
        migration_directory,
        "001_create_users.py",
        "CreateUsers",
        """
self.create_table(
    "users",
    {"id": "INTEGER PRIMARY KEY"},
)
""",
        'self.drop_table("users")',
    )

    write_migration(
        migration_directory,
        "002_create_posts.py",
        "CreatePosts",
        """
self.create_table(
    "posts",
    {
        "id": "INTEGER PRIMARY KEY",
        "user_id": "INTEGER NOT NULL",
    },
    constraints=(
        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE",
    ),
)
""",
        'self.drop_table("posts")',
    )

    runner = MigrationRunner(database, migration_directory)
    runner.migrate()

    database.execute("INSERT INTO users (id) VALUES (1)")
    database.execute("INSERT INTO posts (id, user_id) VALUES (1, 1)")

    executed = runner.fresh()

    assert executed == [
        "001_create_users.py",
        "002_create_posts.py",
    ]

    assert database.scalar("SELECT COUNT(*) FROM users") == 0
    assert database.scalar("SELECT COUNT(*) FROM posts") == 0
    assert database.scalar("SELECT COUNT(*) FROM izanagi_migrations") == 2

    assert database.scalar("PRAGMA foreign_keys") == 1


def test_migrate_reset_rolls_back_all_batches(
    database,
    migration_directory,
):
    write_migration(
        migration_directory,
        "001_create_users.py",
        "CreateUsers",
        'self.create_table("users", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("users")',
    )

    runner = MigrationRunner(database, migration_directory)
    runner.migrate()

    write_migration(
        migration_directory,
        "002_create_posts.py",
        "CreatePosts",
        'self.create_table("posts", {"id": "INTEGER PRIMARY KEY"})',
        'self.drop_table("posts")',
    )

    runner.migrate()

    rolled_back = runner.reset()

    assert rolled_back == [
        "002_create_posts.py",
        "001_create_users.py",
    ]

    assert (
        database.scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'users'"
        )
        == 0
    )
