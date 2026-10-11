import json
import os
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

Model = TypeVar("Model", bound=BaseModel)


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(content)
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def write_model(path: Path, model: BaseModel) -> None:
    write_atomic(path, model.model_dump_json(indent=2))


def read_model(path: Path, model_type: type[Model]) -> Model:
    return model_type.model_validate_json(path.read_text(encoding="utf-8"))


def write_jsonl(path: Path, models: Iterable[BaseModel]) -> None:
    write_atomic(path, "".join(model.model_dump_json() + "\n" for model in models))


def read_jsonl(path: Path, model_type: type[Model]) -> Iterator[Model]:
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield model_type.model_validate(json.loads(line))
