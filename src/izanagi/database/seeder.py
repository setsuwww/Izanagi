from izanagi.database.connection import Database


class Seeder:
    def __init__(self, database: Database) -> None:
        self.database = database

    def run(self) -> None:
        raise NotImplementedError("Seeder subclasses must implement run().")

    def call(self, seeder_class: type["Seeder"]) -> None:
        if (
            not isinstance(seeder_class, type)
            or not issubclass(seeder_class, Seeder)
            or seeder_class is Seeder
        ):
            raise TypeError("seeder_class must be a Seeder subclass.")

        with self.database.transaction():
            seeder_class(self.database).run()
