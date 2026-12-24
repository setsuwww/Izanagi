import importlib.util
import inspect
import sys
from pathlib import Path

from izanagi.database.connection import Database
from izanagi.database.seeder import Seeder


class SeederRunner:
    def __init__(
        self,
        database: Database,
        directory: Path,
    ) -> None:
        self.database = database
        self.directory = Path(directory)

    def _load_seeder(self, path: Path) -> type[Seeder]:
        module_name = f"_izanagi_seeder_{path.stem}"

        spec = importlib.util.spec_from_file_location(
            module_name,
            path,
        )

        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load seeder module: {path.name}")

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module

        try:
            spec.loader.exec_module(module)
        finally:
            sys.modules.pop(module_name, None)

        seeders = [
            member
            for _, member in inspect.getmembers(module, inspect.isclass)
            if (
                issubclass(member, Seeder)
                and member is not Seeder
                and member.__module__ == module_name
            )
        ]

        if not seeders:
            raise ValueError(f"No Seeder subclass found in {path.name}.")

        if len(seeders) > 1:
            raise ValueError(f"Multiple Seeder subclasses found in {path.name}.")

        return seeders[0]

    def discover(self) -> list[type[Seeder]]:
        if not self.directory.exists():
            return []

        if not self.directory.is_dir():
            raise NotADirectoryError(f"Seeder path is not a directory: {self.directory}")

        seeder_files = sorted(
            path for path in self.directory.glob("*.py") if path.name != "__init__.py"
        )

        directory_string = str(self.directory.resolve())
        previous_modules = set(sys.modules)

        sys.path.insert(0, directory_string)

        try:
            seeders = [self._load_seeder(path) for path in seeder_files]
        finally:
            sys.path.remove(directory_string)

            for module_name in set(sys.modules) - previous_modules:
                module = sys.modules[module_name]
                module_file = getattr(module, "__file__", None)

                if module_file is None:
                    continue

                try:
                    Path(module_file).resolve().relative_to(self.directory.resolve())
                except ValueError:
                    continue

                sys.modules.pop(module_name, None)

        return seeders

    def run(
        self,
        seeder_class: str | None = None,
    ) -> list[str]:
        seeders = self.discover()

        if seeder_class is not None:
            matches = [seeder for seeder in seeders if seeder.__name__ == seeder_class]

            if not matches:
                raise LookupError(f"Seeder '{seeder_class}' not found.")

            seeders = matches

        executed = []

        for seeder in seeders:
            with self.database.transaction():
                seeder(self.database).run()

            executed.append(seeder.__name__)

        return executed
