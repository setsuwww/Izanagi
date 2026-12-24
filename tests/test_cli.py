from pathlib import Path

import pytest

from izanagi.cli import create_parser
from izanagi.generator import create_project


def test_cli_parser_name():
    parser = create_parser()

    assert parser.prog == "izanagi"


def test_cli_parser_description():
    parser = create_parser()

    assert "MCRV architecture" in parser.description


def test_create_project(tmp_path: Path):
    project = create_project("my-project", tmp_path)

    assert project.exists()
    assert (project / "app/model").is_dir()
    assert (project / "app/controller").is_dir()
    assert (project / "app/route").is_dir()

    assert (project / "app/view").is_dir()
    assert (project / "app/view/index.html").is_file()
    assert (project / "app/view/user.html").is_file()
    assert (project / "app/view/layouts/app.html").is_file()
    assert (project / "app/view/components/navigation.html").is_file()

    index = (project / "app/view/index.html").read_text()
    user = (project / "app/view/user.html").read_text()

    assert '{% extends "layouts/app.html" %}' in index
    assert '{% extends "layouts/app.html" %}' in user

    assert (project / "config/settings.py").is_file()
    assert (project / "database/connection.py").is_file()
    assert (project / "database/seeders/user_seeder.py").is_file()
    assert (project / "database/migrations/0001_create_users_table.py").is_file()

    assert (project / "main.py").is_file()
    assert (project / ".env").is_file()


def test_create_project_rejects_non_empty_directory(tmp_path: Path):
    project = tmp_path / "my-project"
    project.mkdir()
    (project / "important.txt").write_text("Do not overwrite")

    with pytest.raises(FileExistsError):
        create_project("my-project", tmp_path)

    assert (project / "important.txt").read_text() == "Do not overwrite"
