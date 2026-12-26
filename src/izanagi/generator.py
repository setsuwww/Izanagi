from pathlib import Path

PROJECT_DIRECTORIES = [
    "app/model",
    "app/controller",
    "app/route",
    "app/view",
    "app/view/layouts",
    "app/view/components",
    "config",
    "database/migrations",
    "database/seeders",
]

FRONTEND_DIRECTORIES = [
    "resources/css",
    "resources/js",
    "public/build",
]

FRONTEND_FILES = {
    "package.json": """{
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build"
  },
  "devDependencies": {
    "@tailwindcss/vite": "latest",
    "tailwindcss": "latest",
    "vite": "latest"
  }
}
""",
    "vite.config.js": """import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
    plugins: [tailwindcss()],

    base: "/build/",

    build: {
        outDir: "public/build",
        emptyOutDir: true,
        manifest: "manifest.json",

        rollupOptions: {
            input: "resources/js/app.js",
        },
    },

    server: {
        host: "127.0.0.1",
        port: 5173,
        strictPort: true,
    },
});
""",
    "resources/css/app.css": """@import "tailwindcss";
""",
    "resources/js/app.js": """import "../css/app.css";

console.log("Izanagi frontend ready.");
""",
}


PROJECT_FILES = {
    "app/model/__init__.py": "",
    "app/controller/__init__.py": "",
    "app/route/__init__.py": "",
    "config/__init__.py": "",
    "database/__init__.py": "",
    "database/migrations/__init__.py": "",
    "database/seeders/__init__.py": "",
    "database/migrations/0001_create_users_table.py": """from izanagi.database import Migration


class CreateUsersTable(Migration):
    def up(self) -> None:
        self.create_table(
            "users",
            {
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "name": "TEXT NOT NULL",
                "email": "TEXT NOT NULL UNIQUE",
                "password_hash": "TEXT",
                "is_active": "INTEGER NOT NULL DEFAULT 1",
                "created_at": "TEXT NOT NULL",
                "updated_at": "TEXT NOT NULL",
            },
        )

        self.create_table(
            "sessions",
            {
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "user_id": "INTEGER NOT NULL",
                "token_hash": "TEXT NOT NULL UNIQUE",
                "expires_at": "TEXT NOT NULL",
                "created_at": "TEXT NOT NULL",
            },
            constraints=(
                "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE",
            ),
        )

    def down(self) -> None:
        self.drop_table("sessions")
        self.drop_table("users")
""",
    "database/seeders/user_seeder.py": '''from izanagi.database import Seeder


class UserSeeder(Seeder):
    def run(self) -> None:
        self.database.execute(
            """
            INSERT OR IGNORE INTO users (
                id,
                name,
                email,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, datetime('now'), datetime('now'))
            """,
            (
                1,
                "Administrator",
                "admin@example.com",
            ),
        )
''',
    "app/view/layouts/app.html": """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <title>{% block title %}Izanagi Application{% endblock %}</title>

    {{ vite() }}

    {% block head %}{% endblock %}
</head>
<body>
    {% include "components/navigation.html" %}

    <main>
        {% block content %}{% endblock %}
    </main>

    {% block scripts %}{% endblock %}
</body>
</html>

""",
    "app/view/components/navigation.html": """<header>
    <nav>
        <a href="/">Home</a>
        <a href="/user">Users</a>
    </nav>
</header>
""",
    "app/view/index.html": """{% extends "layouts/app.html" %}

{% block title %}Home | Izanagi{% endblock %}

{% block content %}
    <h1>Welcome to Izanagi!</h1>
    <p>Your application is ready.</p>
{% endblock %}
""",
    "app/view/user.html": """{% extends "layouts/app.html" %}

{% block title %}Users | Izanagi{% endblock %}

{% block content %}
    <h1>User Page</h1>
{% endblock %}
""",
    "config/settings.py": """from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "Izanagi Application"
APP_ENV = "development"
APP_DEBUG = True

DATABASE_URL = f"sqlite:///{BASE_DIR / 'database' / 'izanagi.db'}"
""",
    "database/connection.py": """from pathlib import Path

from izanagi import Database

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "database" / "izanagi.db"

_database = Database(DATABASE_PATH)


def get_database() -> Database:
    return _database
""",
    ".env": """APP_NAME=Izanagi Application
APP_ENV=development
APP_DEBUG=true
""",
    ".gitignore": """.env
__pycache__/
*.py[cod]
.venv/
database/*.db
.pytest_cache/
.ruff_cache/
""",
    "main.py": """from izanagi import Application

app = Application()
""",
    "README.md": """# Izanagi Application

A web application built with Izanagi.

## Structure

- Model: Data and database models.
- Controller: Application logic.
- Route: Custom HTTP routes.
- View: HTML templates and pages.
- Config: Application configuration.
- Database: Database connection, migrations, and seeders.

## Development

Run the application:

```bash
izanagi dev
```

## Database

Create a migration:

```bash
izanagi make:migration create_posts_table
```

Run migrations:

```bash
izanagi migrate
```

Check migration status:

```bash
izanagi migrate:status
```

Rollback the latest migration batch:

```bash
izanagi migrate:rollback
```

Drop all tables and rerun migrations:

```bash
izanagi migrate:fresh
```

Rollback all migration batches:

```bash
izanagi migrate:reset
```

Run database seeders:

```bash
izanagi db:seed
```
""",
}


def create_project(
    name: str,
    destination: Path,
    frontend: bool = False,
) -> Path:
    project_path = destination / name

    if project_path.exists() and any(project_path.iterdir()):
        raise FileExistsError(f"Directory '{project_path}' already exists and is not empty.")

    project_path.mkdir(parents=True, exist_ok=True)

    directories = list(PROJECT_DIRECTORIES)
    files = dict(PROJECT_FILES)

    if frontend:
        directories.extend(FRONTEND_DIRECTORIES)
        files.update(FRONTEND_FILES)

    for directory in directories:
        (project_path / directory).mkdir(parents=True, exist_ok=True)

    for filename, content in files.items():
        file_path = project_path / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")

    gitignore = project_path / ".gitignore"

    if frontend:
        with gitignore.open("a", encoding="utf-8") as file:
            file.write("\nnode_modules/\n")

    return project_path
