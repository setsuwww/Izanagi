# Izanagi

**Create with purpose. Build with Izanagi.**

Izanagi is a Python web framework built around the **MCRV architecture** — Model, Controller, Route, and View.

It provides a structured application foundation, an integrated CLI, database tools, middleware support, and authentication utilities.

## Features

- **MCRV Architecture** — Organize applications into Model, Controller, Route, and View.
- **Built-in CLI** — Generate projects, migrations, seeders, and application contexts.
- **HTTP Engine** — ASGI-based request handling and routing.
- **Automatic View Routing** — Serve HTML views without defining a route for every page.
- **Database** — SQLite connection management, transactions, and model operations.
- **Migrations** — Run, rollback, reset, and refresh database migrations.
- **Seeders** — Populate databases with initial or sample data.
- **Middleware** — Global middleware, middleware groups, and route-level middleware.
- **Authentication** — Password hashing, session management, and authentication middleware.
- **Templates** — Render dynamic HTML using Jinja2.

## Requirements

- Python 3.11 or newer.

## Installation

```bash
pip install izanagi
```

## Quick Start

Create a new project:

```bash
izanagi init my-project
```

Move into the project directory:

```bash
cd my-project
```

Run database migrations:

```bash
izanagi migrate
```

Start the development server:

```bash
izanagi dev
```

By default, the development server runs at `http://127.0.0.1:8000`.

## Project Structure

A generated Izanagi project follows this structure:

```text
my-project/
├── app/
│   ├── model/
│   ├── controller/
│   ├── route/
│   └── view/
│       ├── index.html
│       └── user.html
├── config/
│   └── settings.py
├── database/
│   ├── migrations/
│   ├── seeders/
│   └── connection.py
├── .env
├── .gitignore
├── main.py
└── README.md
```

### MCRV Architecture

| Component | Responsibility |
|---|---|
| Model | Data structure and database interaction |
| Controller | Application logic |
| Route | HTTP endpoint definitions |
| View | User interface and HTML presentation |

## CLI Commands

Izanagi provides commands for common development tasks.

| Command | Description |
|---|---|
| `izanagi init <name>` | Create a new project |
| `izanagi dev` | Start the development server |
| `izanagi make:migration <name>` | Generate a migration |
| `izanagi migrate` | Run pending migrations |
| `izanagi migrate:status` | Display migration status |
| `izanagi migrate:rollback` | Roll back the latest migration batch |
| `izanagi migrate:reset` | Roll back all applied migrations |
| `izanagi migrate:fresh` | Drop application tables and rerun migrations |
| `izanagi make:seeder <name>` | Generate a seeder |
| `izanagi db:seed` | Run database seeders |
| `izanagi createcontext <name>` | Generate an application context |
| `izanagi --version` | Display the framework version |

**Note:** Run project-specific database commands from the generated project directory.

`migrate:fresh` is destructive: it drops existing application tables and recreates them. Do not run it against a database containing data you need to preserve.

## Database

Izanagi currently uses SQLite as its initial database backend.

The framework provides:

- Database connection management.
- Parameterized SQL execution.
- Transaction support.
- Model-based database operations.
- Migration management.
- Database seeders.

## Middleware

Izanagi supports global middleware and middleware groups.

Built-in middleware includes:

- Authentication middleware.
- Guest middleware.
- Required-authentication middleware.
- CORS middleware.
- Request logging.
- Security headers.

## Authentication

Izanagi includes authentication utilities with:

- Password hashing using PBKDF2-HMAC-SHA256.
- User registration and login.
- Database-backed sessions.
- Session expiration.
- HTTP-only session cookies.
- Authentication and guest middleware.

## Development

Clone the repository:

```bash
git clone <repository-url>
cd izanagi
```

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the framework in editable mode with development dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run tests:

```bash
python -m pytest -v
```

Run lint checks:

```bash
python -m ruff check .
```

Format the code:

```bash
python -m ruff format .
```

## License

Izanagi is licensed under the MIT License.

See [LICENSE](LICENSE) for details.
