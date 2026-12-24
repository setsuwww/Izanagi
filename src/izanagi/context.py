import re
from datetime import datetime
from pathlib import Path


def _normalize_name(name: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip()).strip("_").lower()

    if not normalized or not normalized[0].isalpha():
        raise ValueError("Context name must start with a letter.")

    return normalized


def _pluralize(name: str) -> str:
    if name.endswith(("s", "x", "z", "ch", "sh")):
        return f"{name}es"

    if name.endswith("y") and len(name) > 1 and name[-2] not in "aeiou":
        return f"{name[:-1]}ies"

    return f"{name}s"


def _pascal_case(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("_"))


def _build_files(name: str, plural: str, class_name: str) -> dict[str, str]:
    table = plural
    controller_class = f"{class_name}Controller"
    model_class = f"{class_name}Model"

    migration_class = f"Create{_pascal_case(plural)}Table"

    files = {
        f"app/model/{name}_model.py": f'''from izanagi.database import Model


class {model_class}(Model):
    table = "{table}"
    fillable = ("title", "description", "is_active")
''',
        f"app/controller/{name}_controller.py": f'''from app.model.{name}_model import {model_class}
from database.connection import get_database
from izanagi import Response


class {controller_class}:
    def __init__(self, app) -> None:
        self.app = app
        self.model = {model_class}(get_database())

    def _find(self, request):
        try:
            identifier = int(request.path_params["id"])
        except (ValueError, TypeError, KeyError):
            return None

        return self.model.find(identifier)

    def index(self, request):
        return self.app.render(
            "{plural}/index.html",
            {{"items": self.model.all()}},
        )

    def create(self, request):
        return self.app.render(
            "{plural}/create.html",
            {{"error": request.query_params.get("error")}},
        )

    async def store(self, request):
        form = await request.form()
        title = form.get("title", "").strip()

        if not title:
            return Response.redirect(
                "/{plural}/create?error=Title+is+required"
            )

        self.model.create(
            {{
                "title": title,
                "description": form.get("description", "").strip(),
                "is_active": 1 if form.get("is_active") else 0,
            }}
        )

        return Response.redirect("/{plural}")

    def show(self, request):
        item = self._find(request)

        if item is None:
            return Response.not_found()

        return self.app.render(
            "{plural}/show.html",
            {{"item": item}},
        )

    def edit(self, request):
        item = self._find(request)

        if item is None:
            return Response.not_found()

        return self.app.render(
            "{plural}/edit.html",
            {{"item": item, "error": request.query_params.get("error")}},
        )

    async def update(self, request):
        item = self._find(request)

        if item is None:
            return Response.not_found()

        form = await request.form()
        title = form.get("title", "").strip()

        if not title:
            return Response.redirect(
                f"/{plural}/{{item['id']}}/edit?error=Title+is+required"
            )

        self.model.update(
            item["id"],
            {{
                "title": title,
                "description": form.get("description", "").strip(),
                "is_active": 1 if form.get("is_active") else 0,
            }},
        )

        return Response.redirect(f"/{plural}/{{item['id']}}")

    def destroy(self, request):
        item = self._find(request)

        if item is None:
            return Response.not_found()

        self.model.delete(item["id"])
        return Response.redirect("/{plural}")
''',
        f"app/route/{name}_route.py": f"""from app.controller.{name}_controller import {controller_class}


def register(app):
    controller = {controller_class}(app)

    app.get("/{plural}")(controller.index)
    app.get("/{plural}/create")(controller.create)
    app.post("/{plural}")(controller.store)

    app.get("/{plural}/{{id}}")(controller.show)
    app.get("/{plural}/{{id}}/edit")(controller.edit)
    app.post("/{plural}/{{id}}/update")(controller.update)
    app.post("/{plural}/{{id}}/delete")(controller.destroy)
""",
        f"database/seeders/{name}_seeder.py": f"""from izanagi.database import Seeder


class {class_name}Seeder(Seeder):
    def run(self) -> None:
        pass
""",
        f"database/migrations/{datetime.now().strftime('%Y%m%d%H%M%S%f')}_create_{table}_table.py": f'''from izanagi.database import Migration


class {migration_class}(Migration):
    def up(self) -> None:
        self.create_table(
            "{table}",
            {{
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "title": "TEXT NOT NULL",
                "description": "TEXT NOT NULL DEFAULT ''",
                "is_active": "INTEGER NOT NULL DEFAULT 1",
                "created_at": "TEXT NOT NULL",
                "updated_at": "TEXT NOT NULL",
            }},
        )

    def down(self) -> None:
        self.drop_table("{table}")
''',
        f"app/view/{plural}/index.html": f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{class_name} Management</title>
</head>
<body>
    <h1>{class_name} Management</h1>

    <a href="/{plural}/create">Create {class_name}</a>

    <ul>
        {{% for item in items %}}
        <li>
            <a href="/{plural}/{{{{ item.id }}}}">
                {{{{ item.title }}}}
            </a>
            <a href="/{plural}/{{{{ item.id }}}}/edit">Edit</a>

            <form method="post" action="/{plural}/{{{{ item.id }}}}/delete">
                <button type="submit">Delete</button>
            </form>
        </li>
        {{% else %}}
        <li>No data available.</li>
        {{% endfor %}}
    </ul>
</body>
</html>
""",
        f"app/view/{plural}/create.html": f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Create {class_name}</title>
</head>
<body>
    <h1>Create {class_name}</h1>

    {{% if error %}}<p>{{{{ error }}}}</p>{{% endif %}}

    <form method="post" action="/{plural}">
        <label>Title</label>
        <input type="text" name="title" required>

        <label>Description</label>
        <textarea name="description"></textarea>

        <label>
            <input type="checkbox" name="is_active" checked>
            Active
        </label>

        <button type="submit">Save</button>
    </form>

    <a href="/{plural}">Back</a>
</body>
</html>
""",
        f"app/view/{plural}/edit.html": f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Edit {class_name}</title>
</head>
<body>
    <h1>Edit {class_name}</h1>

    {{% if error %}}<p>{{{{ error }}}}</p>{{% endif %}}

    <form method="post" action="/{plural}/{{{{ item.id }}}}/update">
        <label>Title</label>
        <input
            type="text"
            name="title"
            value="{{{{ item.title }}}}"
            required
        >

        <label>Description</label>
        <textarea name="description">{{{{ item.description }}}}</textarea>

        <label>
            <input
                type="checkbox"
                name="is_active"
                {{% if item.is_active %}}checked{{% endif %}}
            >
            Active
        </label>

        <button type="submit">Update</button>
    </form>

    <a href="/{plural}">Back</a>
</body>
</html>
""",
        f"app/view/{plural}/show.html": f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{{{{ item.title }}}}</title>
</head>
<body>
    <h1>{{{{ item.title }}}}</h1>
    <p>{{{{ item.description }}}}</p>
    <p>Status: {{{{ "Active" if item.is_active else "Inactive" }}}}</p>

    <a href="/{plural}/{{{{ item.id }}}}/edit">Edit</a>
    <a href="/{plural}">Back</a>
</body>
</html>
""",
    }

    return files


def create_context(project_root: Path, name: str) -> list[Path]:
    project_root = Path(project_root).resolve()

    if not (project_root / "main.py").is_file():
        raise FileNotFoundError(
            "main.py not found. Run this command from an Izanagi project directory."
        )

    if not (project_root / "database" / "connection.py").is_file():
        raise FileNotFoundError(
            "database/connection.py not found. Run this command from an Izanagi project directory."
        )

    normalized = _normalize_name(name)
    plural = _pluralize(normalized)
    class_name = _pascal_case(normalized)

    files = _build_files(normalized, plural, class_name)

    targets = [project_root / relative for relative in files]

    existing = [path for path in targets if path.exists()]

    if existing:
        raise FileExistsError(
            f"Context '{normalized}' already has generated files: "
            + ", ".join(str(path.relative_to(project_root)) for path in existing)
        )

    created = []

    for relative, content in files.items():
        target = project_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(target)

    return created
