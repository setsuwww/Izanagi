from pathlib import Path

import pytest

from izanagi.database import Database, Seeder, SeederRunner


@pytest.fixture
def database():
    db = Database(":memory:")
    db.execute(
        """
        CREATE TABLE items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
        """
    )

    yield db
    db.close()


@pytest.fixture
def seeder_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "seeders"
    directory.mkdir()
    return directory


def write_seeder(
    directory: Path,
    filename: str,
    class_name: str,
    run_code: str,
) -> Path:
    content = f"""from izanagi.database import Seeder


class {class_name}(Seeder):
    def run(self) -> None:
{run_code}
"""

    path = directory / filename
    path.write_text(content, encoding="utf-8")
    return path


def test_seeder_runner_runs_seeder(database, seeder_directory):
    write_seeder(
        seeder_directory,
        "item_seeder.py",
        "ItemSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Apple",),
        )""",
    )

    runner = SeederRunner(database, seeder_directory)

    assert runner.run() == ["ItemSeeder"]
    assert database.scalar("SELECT COUNT(*) FROM items") == 1


def test_seeder_runner_runs_seeders_in_order(
    database,
    seeder_directory,
):
    write_seeder(
        seeder_directory,
        "zebra_seeder.py",
        "ZebraSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Zebra",),
        )""",
    )

    write_seeder(
        seeder_directory,
        "apple_seeder.py",
        "AppleSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Apple",),
        )""",
    )

    runner = SeederRunner(database, seeder_directory)

    assert runner.run() == ["AppleSeeder", "ZebraSeeder"]


def test_seeder_runner_runs_selected_class(
    database,
    seeder_directory,
):
    write_seeder(
        seeder_directory,
        "apple_seeder.py",
        "AppleSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Apple",),
        )""",
    )

    write_seeder(
        seeder_directory,
        "banana_seeder.py",
        "BananaSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Banana",),
        )""",
    )

    runner = SeederRunner(database, seeder_directory)

    assert runner.run("BananaSeeder") == ["BananaSeeder"]
    assert database.scalar("SELECT name FROM items") == "Banana"


def test_seeder_runner_raises_for_unknown_class(
    database,
    seeder_directory,
):
    runner = SeederRunner(database, seeder_directory)

    with pytest.raises(LookupError):
        runner.run("UnknownSeeder")


def test_seeder_runner_returns_empty_for_missing_directory(
    database,
    tmp_path,
):
    runner = SeederRunner(database, tmp_path / "missing")

    assert runner.run() == []


def test_seeder_runner_rolls_back_failed_seeder(
    database,
    seeder_directory,
):
    write_seeder(
        seeder_directory,
        "failed_seeder.py",
        "FailedSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Apple",),
        )
        raise RuntimeError("Seeder failed")""",
    )

    runner = SeederRunner(database, seeder_directory)

    with pytest.raises(RuntimeError, match="Seeder failed"):
        runner.run()

    assert database.scalar("SELECT COUNT(*) FROM items") == 0


def test_seeder_runner_rejects_module_without_seeder(
    database,
    seeder_directory,
):
    (seeder_directory / "invalid_seeder.py").write_text(
        "VALUE = 123",
        encoding="utf-8",
    )

    runner = SeederRunner(database, seeder_directory)

    with pytest.raises(ValueError, match="No Seeder subclass"):
        runner.run()


def test_seeder_runner_rejects_multiple_seeders(
    database,
    seeder_directory,
):
    (seeder_directory / "multiple_seeder.py").write_text(
        """
from izanagi.database import Seeder


class FirstSeeder(Seeder):
    def run(self):
        pass


class SecondSeeder(Seeder):
    def run(self):
        pass
""",
        encoding="utf-8",
    )

    runner = SeederRunner(database, seeder_directory)

    with pytest.raises(ValueError, match="Multiple Seeder"):
        runner.run()


def test_seeder_can_call_another_seeder(
    database,
    seeder_directory,
):
    write_seeder(
        seeder_directory,
        "admin_seeder.py",
        "AdminSeeder",
        """        self.database.execute(
            "INSERT INTO items (name) VALUES (?)",
            ("Administrator",),
        )""",
    )

    (seeder_directory / "database_seeder.py").write_text(
        """
from izanagi.database import Seeder
from admin_seeder import AdminSeeder


class DatabaseSeeder(Seeder):
    def run(self):
        self.call(AdminSeeder)
""",
        encoding="utf-8",
    )

    runner = SeederRunner(database, seeder_directory)

    assert runner.run("DatabaseSeeder") == ["DatabaseSeeder"]
    assert database.scalar("SELECT name FROM items") == "Administrator"


def test_seeder_call_rejects_invalid_class(database):
    seeder = Seeder(database)

    with pytest.raises(TypeError):
        seeder.call(str)


def test_seeder_call_rejects_base_seeder(database):
    seeder = Seeder(database)

    with pytest.raises(TypeError):
        seeder.call(Seeder)
