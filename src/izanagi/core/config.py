from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    project_root: Path
    view_directory: Path
    debug: bool = True

    @classmethod
    def from_project(
        cls,
        project_root: Path | str | None = None,
        view_directory: Path | str | None = None,
        debug: bool = True,
    ) -> "Config":
        root = Path(project_root or Path.cwd()).resolve()
        views = Path(view_directory or root / "app" / "view").resolve()

        return cls(
            project_root=root,
            view_directory=views,
            debug=debug,
        )
