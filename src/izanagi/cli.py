import argparse
import importlib.util
import re
import sys
from datetime import datetime
from pathlib import Path

import uvicorn

from izanagi import __version__
from izanagi.context import create_context
from izanagi.database import MigrationRunner, SeederRunner
from izanagi.generator import create_project


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="izanagi",
        description="A Python web framework built around MCRV architecture.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    commands = parser.add_subparsers(dest="command")

    init_parser = commands.add_parser(
        "init",
        help="Create a new Izanagi project.",
    )
    init_parser.add_argument("name", help="Name of the project.")
    init_parser.add_argument(
        "--frontend",
        action="store_true",
        help="Include Vite and Tailwind CSS frontend setup.",
    )

    dev_parser = commands.add_parser(
        "dev",
        help="Run the development server.",
    )
    dev_parser.add_argument("--host", default="127.0.0.1")
    dev_parser.add_argument("--port", type=int, default=8000)
    dev_parser.add_argument(
        "--reload",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable or disable automatic reload.",
    )

    commands.add_parser(
        "migrate",
        help="Run pending database migrations.",
    )
    commands.add_parser(
        "migrate:fresh",
        help="Drop all application tables and rerun migrations.",
    )
    commands.add_parser(
        "migrate:rollback",
        help="Rollback the latest migration batch.",
    )
    commands.add_parser(
        "migrate:reset",
        help="Rollback all applied migrations.",
    )
    commands.add_parser(
        "migrate:status",
        help="Show database migration status.",
    )

    make_migration_parser = commands.add_parser(
        "make:migration",
        help="Create a new database migration.",
    )
    make_migration_parser.add_argument(
        "name",
        help="Migration name, for example create_posts_table.",
    )

    seed_parser = commands.add_parser(
        "db:seed",
        help="Run database seeders.",
    )
    seed_parser.add_argument(
        "--class",
        dest="seeder_class",
        help="Run only the specified seeder class.",
    )

    make_seeder_parser = commands.add_parser(
        "make:seeder",
        help="Create a new database seeder.",
    )
    make_seeder_parser.add_argument(
        "name",
        help="Seeder class name, for example ProductSeeder.",
    )

    context_parser = commands.add_parser(
        "createcontext",
        help="Generate a complete application context.",
    )
    context_parser.add_argument(
        "name",
        help="Context name, for example product, post, or category.",
    )

    return parser


def load_project_database(project_root: Path):
    connection_file = project_root / "database" / "connection.py"

    if not connection_file.is_file():
        raise FileNotFoundError(
            "database/connection.py not found. Run this command from an Izanagi project directory."
        )

    spec = importlib.util.spec_from_file_location(
        "_izanagi_project_database",
        connection_file,
    )

    if spec is None or spec.loader is None:
        raise ImportError("Cannot load project database connection.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    get_database = getattr(module, "get_database", None)

    if not callable(get_database):
        raise TypeError("database/connection.py must define get_database() as a callable function.")

    return get_database()


def run_migrations(project_root: Path, command: str) -> None:
    database = load_project_database(project_root)

    try:
        runner = MigrationRunner(
            database,
            project_root / "database" / "migrations",
        )

        if command == "migrate":
            results = runner.migrate()
            label = "Migrated"

        elif command == "migrate:fresh":
            results = runner.fresh()
            label = "Migrated"

        elif command == "migrate:rollback":
            results = runner.rollback()
            label = "Rolled back"

        elif command == "migrate:reset":
            results = runner.reset()
            label = "Rolled back"

        elif command == "migrate:status":
            results = runner.status()

            if not results:
                print("No migrations found.")
                return

            print(f"{'Migration':<55} {'Status':<10} Batch")
            print("-" * 80)

            for item in results:
                batch = item["batch"] if item["batch"] is not None else "-"
                print(f"{item['migration']:<55} {item['status']:<10} {batch}")

            return

        else:
            raise ValueError(f"Unsupported migration command: {command}")

        if not results:
            message = (
                "Nothing to migrate."
                if command in {"migrate", "migrate:fresh"}
                else "Nothing to rollback."
            )
            print(message)
        else:
            for migration in results:
                print(f"{label}: {migration}")

    finally:
        database.close()


def run_seeders(
    project_root: Path,
    seeder_class: str | None = None,
) -> None:
    database = load_project_database(project_root)

    try:
        runner = SeederRunner(
            database,
            project_root / "database" / "seeders",
        )

        results = runner.run(seeder_class=seeder_class)

        if not results:
            print("Nothing to seed.")
        else:
            for seeder in results:
                print(f"Seeded: {seeder}")

    finally:
        database.close()


def make_migration(project_root: Path, name: str) -> Path:
    normalized_name = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip()).strip("_").lower()

    if not normalized_name:
        raise ValueError("Migration name must contain letters or numbers.")

    if normalized_name[0].isdigit():
        normalized_name = f"migration_{normalized_name}"

    directory = project_root / "database" / "migrations"
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    filename = f"{timestamp}_{normalized_name}.py"
    migration_path = directory / filename

    if migration_path.exists():
        raise FileExistsError(f"Migration '{filename}' already exists.")

    class_name = "".join(word.capitalize() for word in normalized_name.split("_"))

    content = f"""from izanagi.database import Migration


class {class_name}(Migration):
    def up(self) -> None:
        raise NotImplementedError(
            "Implement the up() method for {normalized_name}."
        )

    def down(self) -> None:
        raise NotImplementedError(
            "Implement the down() method for {normalized_name}."
        )
"""

    migration_path.write_text(content, encoding="utf-8")
    return migration_path


def make_seeder(project_root: Path, name: str) -> Path:
    normalized_name = name.strip()

    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", normalized_name):
        raise ValueError("Seeder name must be a valid PascalCase class name.")

    if not normalized_name.endswith("Seeder"):
        normalized_name += "Seeder"

    snake_name = re.sub(
        r"(?<!^)(?=[A-Z])",
        "_",
        normalized_name.removesuffix("Seeder"),
    ).lower()

    filename = f"{snake_name}_seeder.py"
    directory = project_root / "database" / "seeders"
    directory.mkdir(parents=True, exist_ok=True)

    seeder_path = directory / filename

    if seeder_path.exists():
        raise FileExistsError(f"Seeder '{filename}' already exists.")

    content = f"""from izanagi.database import Seeder


class {normalized_name}(Seeder):
    def run(self) -> None:
        pass
"""

    seeder_path.write_text(content, encoding="utf-8")
    return seeder_path


def main() -> None:
    parser = create_parser()
    args = parser.parse_args()
    project_root = Path.cwd()

    if args.command == "init":
        try:
            project_path = create_project(
                name=args.name,
                destination=project_root,
                frontend=args.frontend,
            )
        except (FileExistsError, OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            raise SystemExit(1) from error

        print(f"Izanagi project created at: {project_path}")
        print(f"Next, run: cd {args.name}")

        if args.frontend:
            print("\nFrontend setup included: Vite + Tailwind CSS")
            print("Install frontend dependencies:")
            print("  npm install")
            print("\nStart the Vite development server:")
            print("  npm run dev")
            print("\nIn another terminal, start Izanagi:")
            print("  izanagi dev")
        else:
            print("\nStart the application:")
            print("  izanagi dev")

        return

    if args.command == "dev":
        if not (project_root / "main.py").is_file():
            print(
                "Error: main.py not found. Run 'izanagi dev' from your project directory.",
                file=sys.stderr,
            )
            raise SystemExit(1)

        uvicorn.run(
            "main:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
            app_dir=str(project_root),
        )
        return

    migration_commands = {
        "migrate",
        "migrate:fresh",
        "migrate:rollback",
        "migrate:reset",
        "migrate:status",
    }

    if args.command in migration_commands:
        try:
            run_migrations(project_root, args.command)
        except Exception as error:
            print(f"Migration error: {error}", file=sys.stderr)
            raise SystemExit(1) from error
        return

    if args.command == "db:seed":
        try:
            run_seeders(
                project_root,
                seeder_class=args.seeder_class,
            )
        except Exception as error:
            print(f"Seeder error: {error}", file=sys.stderr)
            raise SystemExit(1) from error
        return

    if args.command == "make:migration":
        try:
            migration_path = make_migration(project_root, args.name)
        except (OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            raise SystemExit(1) from error

        print(f"Migration created: {migration_path}")
        return

    if args.command == "make:seeder":
        try:
            seeder_path = make_seeder(project_root, args.name)
        except (OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            raise SystemExit(1) from error

        print(f"Seeder created: {seeder_path}")
        return

    if args.command == "createcontext":
        try:
            created_files = create_context(project_root, args.name)
        except (OSError, ValueError) as error:
            print(f"Context error: {error}", file=sys.stderr)
            raise SystemExit(1) from error

        print(f"Context '{args.name}' created successfully.")

        for path in created_files:
            print(f"  Created: {path.relative_to(project_root)}")

        print("\nNext, run: izanagi migrate")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
