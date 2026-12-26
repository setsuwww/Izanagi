# Izanagi

**Create with purpose. Build with Izanagi.**

Izanagi is a lightweight Python web framework built around the **MCRV architecture** — Model, Controller, Route, and View.

It provides a structured application foundation, an integrated CLI, database tools, middleware support, authentication utilities, and a modern frontend development workflow.

Build server-rendered web applications with Python, Jinja2, Vite, and Tailwind CSS.

## Features

- **MCRV Architecture** — Organize applications into Model, Controller, Route, and View.
- **Built-in CLI** — Generate projects, migrations, seeders, and application contexts.
- **HTTP Engine** — ASGI-based request handling and routing.
- **Automatic View Routing** — Serve HTML views without defining a route for every page.
- **Server-Side Rendering** — Render dynamic HTML using Jinja2.
- **Frontend Integration** — Vite development server, production builds, and Tailwind CSS.
- **Asset Management** — Automatically resolve frontend assets during development and production.
- **Database** — SQLite connection management, transactions, and model operations.
- **Migrations** — Run, rollback, reset, and refresh database migrations.
- **Seeders** — Populate databases with initial or sample data.
- **Middleware** — Global middleware, middleware groups, and route-level middleware.
- **Authentication** — Password hashing, session management, and authentication middleware.

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| Application Architecture | MCRV |
| HTTP Interface | ASGI |
| Template Engine | Jinja2 |
| Database | SQLite |
| Frontend Development | Vite |
| CSS Framework | Tailwind CSS |
| Frontend Assets | JavaScript, CSS |
| Package Management | pip, npm |

## Requirements

- Python 3.11 or newer.
- Node.js and npm (required when using the frontend integration).

## Installation

Install Izanagi using pip:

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

## Frontend Development

Izanagi integrates with Vite and Tailwind CSS to provide a modern frontend development workflow.

Create a project with frontend integration:

```bash
izanagi init my-project --frontend
```

Install frontend dependencies:

```bash
cd my-project
npm install
```

Start the Vite development server:

```bash
npm run dev
```

In another terminal, start the Izanagi development server:

```bash
izanagi dev
```

### Using Frontend Assets

Izanagi provides a `vite()` template helper for loading frontend assets.

Use it inside your Jinja2 layout:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>

    {{ vite() }}
</head>
<body>
    {% block content %}{% endblock %}
</body>
</html>
```

During development, Vite serves frontend assets and provides Hot Module Replacement (HMR).

For production, Vite builds optimized assets and generates a manifest. Izanagi uses the manifest to resolve the generated asset files.

Build frontend assets for production:

```bash
npm run build
```

## Project Structure

A generated Izanagi project follows this structure:

```text
my-project/
├── app/
│   ├── model/
│   ├── controller/
│   ├── route/
│   └── view/
│       ├── layouts/
│       ├── components/
│       ├── index.html
│       └── user.html
├── config/
│   └── settings.py
├── database/
│   ├── migrations/
│   ├── seeders/
│   └── connection.py
├── public/
│   └── build/
├── resources/
│   ├── css/
│   └── js/
├── .env
├── .gitignore
├── main.py
├── package.json
├── vite.config.js
└── README.md
```

The `resources` and `package.json` frontend files are included when the project is generated with `--frontend`.

## MCRV Architecture

Izanagi uses the Model, Controller, Route, and View architecture.

| Component | Responsibility |
|---|---|
| Model | Data structure and database interaction |
| Controller | Application logic |
| Route | HTTP endpoint definitions |
| View | User interface and HTML presentation |

This separation keeps application responsibilities organized and maintainable.

## Views and Templates

Izanagi uses Jinja2 for server-side HTML rendering.

Its template system supports:

- Template inheritance.
- Reusable components.
- Template variables.
- Conditional rendering.
- Loops.
- Custom template filters and globals.

Example:

```html
{% extends "layouts/app.html" %}

{% block content %}
    <h1>Welcome to Izanagi</h1>
    <p>{{ message }}</p>
{% endblock %}
```

Layouts and reusable components can be organized inside `app/view/layouts` and `app/view/components`.

Izanagi also supports automatic view routing, allowing HTML views to be accessed without manually defining a route for every page.

## CLI Commands

Izanagi provides commands for common development tasks.

| Command | Description |
|---|---|
| `izanagi init <name>` | Create a new project |
| `izanagi init <name> --frontend` | Create a project with frontend integration |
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

## Performance Philosophy

Izanagi is designed around a lightweight server-side architecture.

- Python handles application logic and HTTP request processing.
- Jinja2 renders HTML on the server.
- Vite handles frontend development and production asset builds.
- Tailwind CSS generates the styles needed by the application.
- Frontend JavaScript is optional rather than a requirement for rendering every page.

This approach allows applications to deliver standard HTML without requiring a client-side JavaScript framework runtime.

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
