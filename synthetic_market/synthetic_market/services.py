
from __future__ import annotations

from dataclasses import dataclass, field

from .config import Settings, database_path
from .database import Database
from .engine import SimulationService


@dataclass
class AppContext:
    db: Database
    settings: Settings
    service: SimulationService
    active_tasks: list = field(default_factory=list)

    def is_busy(self) -> bool:
        return bool(self.active_tasks)

    @classmethod
    def open(cls, db_path=None, settings=None) -> "AppContext":
        db = Database(db_path or database_path())
        settings = settings or Settings.load()
        return cls(db=db, settings=settings, service=SimulationService(db, settings))

    def save_settings(self) -> None:
        self.settings.save()
        self.service.settings = self.settings

    def close(self) -> None:
        self.db.close()
