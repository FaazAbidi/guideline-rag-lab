from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

from grl.errors import ConflictError, NotFoundError

SETTINGS_FILE = "grl.yaml"


class Settings(BaseModel):
    version: int = 1
    allow_cloud: bool = False
    translation_model: str | None = None


class Workspace:
    def __init__(self, root: Path, settings: Settings):
        self.root = root
        self.settings = settings

    @property
    def guidelines_dir(self) -> Path:
        return self.root / "guidelines"

    @property
    def corpora_dir(self) -> Path:
        return self.root / "corpora"

    @property
    def indexes_dir(self) -> Path:
        return self.root / "indexes"

    @classmethod
    def init(cls, path: Path) -> Workspace:
        root = path.resolve()
        settings_path = root / SETTINGS_FILE
        if settings_path.exists():
            raise ConflictError(f"A workspace already exists at {root}")
        settings = Settings()
        root.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(yaml.safe_dump(settings.model_dump(), sort_keys=False))
        workspace = cls(root, settings)
        for directory in (workspace.guidelines_dir, workspace.corpora_dir, workspace.indexes_dir):
            directory.mkdir(exist_ok=True)
        return workspace

    @classmethod
    def open(cls, path: Path) -> Workspace:
        root = path.resolve()
        settings_path = root / SETTINGS_FILE
        if not settings_path.is_file():
            raise NotFoundError(f"No workspace at {root} (missing {SETTINGS_FILE})")
        settings = Settings.model_validate(yaml.safe_load(settings_path.read_text()) or {})
        return cls(root, settings)

    @classmethod
    def discover(cls, start: Path) -> Workspace:
        current = start.resolve()
        for candidate in (current, *current.parents):
            if (candidate / SETTINGS_FILE).is_file():
                return cls.open(candidate)
        raise NotFoundError(
            f"No workspace found in {current} or its parents; run 'grl init' or pass --workspace"
        )
