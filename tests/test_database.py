import pytest

from izanagi.database import Database, Model


class User(Model):
    table = "users"
    fillable = ("name", "email")


@pytest.fixture
def database():
    db = Database(":memory:")

    db.execute("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            created_at TEXT,
            updated_at TEXT
        )
    """)

    yield db

    db.close()


@pytest.fixture
def users(database):
    return User(database)


def test_database_connection(database):
    assert database.scalar("SELECT 1") == 1


def test_database_execute_and_fetch(database):
    database.execute(
        "INSERT INTO users (name, email) VALUES (?, ?)",
        ("Izanagi", "izanagi@example.com"),
    )

    user = database.fetch_one(
        "SELECT * FROM users WHERE email = ?",
        ("izanagi@example.com",),
    )

    assert user is not None
    assert user["name"] == "Izanagi"


def test_database_fetch_all(database):
    database.executemany(
        "INSERT INTO users (name, email) VALUES (?, ?)",
        [
            ("Izanagi", "izanagi@example.com"),
            ("Susanoo", "susanoo@example.com"),
        ],
    )

    result = database.fetch_all("SELECT * FROM users")

    assert len(result) == 2


def test_database_foreign_keys_are_enabled(database):
    result = database.scalar("PRAGMA foreign_keys")

    assert result == 1


def test_database_transaction_commits(database):
    with database.transaction():
        database.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            ("Izanagi", "izanagi@example.com"),
        )

    assert database.scalar("SELECT COUNT(*) FROM users") == 1


def test_database_transaction_rolls_back(database):
    with pytest.raises(RuntimeError), database.transaction():
        database.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            ("Izanagi", "izanagi@example.com"),
        )

        raise RuntimeError("Rollback transaction")

    assert database.scalar("SELECT COUNT(*) FROM users") == 0


def test_database_nested_transaction(database):
    with database.transaction():
        database.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            ("Izanagi", "izanagi@example.com"),
        )

        with pytest.raises(RuntimeError), database.transaction():
            database.execute(
                "INSERT INTO users (name, email) VALUES (?, ?)",
                ("Susanoo", "susanoo@example.com"),
            )

            raise RuntimeError("Rollback nested transaction")

    assert database.scalar("SELECT COUNT(*) FROM users") == 1


def test_model_create(users):
    user = users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    assert user is not None
    assert user["id"] == 1
    assert user["name"] == "Izanagi"
    assert user["email"] == "izanagi@example.com"


def test_model_automatic_timestamps(users):
    user = users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    assert user is not None
    assert user["created_at"]
    assert user["updated_at"]


def test_model_find(users):
    created = users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    assert created is not None

    user = users.find(created["id"])

    assert user is not None
    assert user["name"] == "Izanagi"


def test_model_find_missing_record(users):
    assert users.find(999) is None


def test_model_all(users):
    users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    users.create(
        {
            "name": "Susanoo",
            "email": "susanoo@example.com",
        }
    )

    result = users.all()

    assert len(result) == 2
    assert result[0]["name"] == "Izanagi"
    assert result[1]["name"] == "Susanoo"


def test_model_where(users):
    users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    result = users.where("name", "Izanagi")

    assert len(result) == 1
    assert result[0]["email"] == "izanagi@example.com"


def test_model_first_where(users):
    users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    result = users.first_where("email", "izanagi@example.com")

    assert result is not None
    assert result["name"] == "Izanagi"


def test_model_update(users):
    user = users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    assert user is not None

    updated = users.update(
        user["id"],
        {"name": "Izanagi Framework"},
    )

    assert updated is not None
    assert updated["name"] == "Izanagi Framework"


def test_model_update_missing_record(users):
    assert users.update(999, {"name": "Unknown"}) is None


def test_model_delete(users):
    user = users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    assert user is not None
    assert users.delete(user["id"]) is True
    assert users.find(user["id"]) is None


def test_model_delete_missing_record(users):
    assert users.delete(999) is False


def test_model_count(users):
    users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    users.create(
        {
            "name": "Susanoo",
            "email": "susanoo@example.com",
        }
    )

    assert users.count() == 2


def test_model_exists(users):
    user = users.create(
        {
            "name": "Izanagi",
            "email": "izanagi@example.com",
        }
    )

    assert user is not None
    assert users.exists(user["id"]) is True
    assert users.exists(999) is False


def test_model_rejects_mass_assignment(users):
    with pytest.raises(ValueError, match="not mass assignable"):
        users.create(
            {
                "name": "Izanagi",
                "email": "izanagi@example.com",
                "is_admin": True,
            }
        )


def test_model_rejects_unknown_query_field(users):
    with pytest.raises(ValueError, match="Unknown model field"):
        users.where("password", "secret")


def test_model_rejects_invalid_table_name(database):
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        Model(database, table="users; DROP TABLE users")


def test_model_rejects_invalid_field_name(database):
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        Model(
            database,
            table="users",
            fillable=("name; DROP TABLE users",),
        )


def test_model_without_timestamps(database):
    database.execute("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)

    categories = Model(
        database,
        table="categories",
        fillable=("name",),
        timestamps=False,
    )

    category = categories.create({"name": "Technology"})

    assert category is not None
    assert category["name"] == "Technology"
    assert "created_at" not in category
    assert "updated_at" not in category


def test_database_file_persistence(tmp_path):
    database_path = tmp_path / "data" / "izanagi.sqlite3"

    database = Database(database_path)

    database.execute("""
        CREATE TABLE settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)

    database.execute(
        "INSERT INTO settings (name) VALUES (?)",
        ("Izanagi",),
    )

    database.close()

    reopened = Database(database_path)

    assert reopened.scalar("SELECT COUNT(*) FROM settings") == 1

    reopened.close()
