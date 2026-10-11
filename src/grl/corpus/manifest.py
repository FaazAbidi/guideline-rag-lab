from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from grl.corpus.models import GuidelineMeta
from grl.errors import InvalidInputError


class ManifestEntry(BaseModel):
    file: Path
    meta: GuidelineMeta


class Manifest(BaseModel):
    corpus: str
    guidelines: list[ManifestEntry]


class _RawEntry(GuidelineMeta):
    file: Path


class _RawManifest(BaseModel):
    corpus: str
    guidelines: list[_RawEntry]


def load_manifest(path: Path) -> Manifest:
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        raw = _RawManifest.model_validate(data)
    except FileNotFoundError as error:
        raise InvalidInputError(f"Manifest not found: {path}") from error
    except (yaml.YAMLError, ValidationError) as error:
        raise InvalidInputError(f"Invalid manifest {path}: {error}") from error
    base = path.parent
    return Manifest(
        corpus=raw.corpus,
        guidelines=[
            ManifestEntry(
                file=(base / entry.file).resolve(),
                meta=GuidelineMeta.model_validate(entry.model_dump(exclude={"file"})),
            )
            for entry in raw.guidelines
        ],
    )
