import json
import re
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from grl.datasets.models import Evidence, Item, McqFormat
from grl.errors import InvalidInputError

_MAIN = "cpgQA_DE_main.json"
_VARIANTS = {
    "mcq4": "cpgQA_DE_4opt.json",
    "mcq5": "cpgQA_DE_5opt.json",
    "mcq6": "cpgQA_DE_6opt.json",
}
_ABSTAIN_VARIANTS = {"mcq6"}
_LABELS = "ABCDEF"
SOURCE_FILES = [_MAIN, *_VARIANTS.values()]
_FIELDS_IN_ITEM = {"question_id", "question_stem", "correct_answer", "context_excerpt"}
_DISTRACTOR = re.compile(r"distractor_\d+")


def _records(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise InvalidInputError(f"Missing {path.name} in {path.parent}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = next((value for value in data.values() if isinstance(value, list)), None)
    if not isinstance(data, list):
        raise InvalidInputError(f"{path} must contain a list of question records")
    return data


def _first_page(value: Any) -> int | None:
    match = re.search(r"\d+", str(value or ""))
    return int(match.group()) if match else None


def _format(record: dict[str, Any], variant: str, abstain_text: str) -> McqFormat:
    options = {label: str(record[label]) for label in _LABELS if label in record}
    abstain = next((label for label, text in options.items() if text == abstain_text), None)
    return McqFormat(
        options=options,
        answer=str(record["answer"]),
        abstain_label=abstain if variant in _ABSTAIN_VARIANTS else None,
    )


def cpgqa_de_titles(directory: Path) -> dict[str, int]:
    titles: dict[str, int] = {}
    for record in _records(directory / _MAIN):
        title = str(record.get("guideline_title"))
        titles[title] = titles.get(title, 0) + 1
    return dict(sorted(titles.items()))


def import_cpgqa_de(directory: Path, guideline_map: dict[str, str]) -> list[Item]:
    main = _records(directory / _MAIN)
    unmapped = sorted({str(r.get("guideline_title")) for r in main} - set(guideline_map))
    if unmapped:
        raise InvalidInputError(f"No guideline mapping for: {'; '.join(unmapped)}")
    variants = {
        name: {str(r["Question_ID"]): r for r in _records(directory / file)}
        for name, file in _VARIANTS.items()
    }
    items = []
    try:
        for record in main:
            item_id = str(record["question_id"])
            excerpt = (record.get("context_excerpt") or "").strip()
            metadata = {
                key: value
                for key, value in record.items()
                if key not in _FIELDS_IN_ITEM and not _DISTRACTOR.fullmatch(key)
            }
            items.append(
                Item(
                    id=item_id,
                    guideline_key=guideline_map[str(record["guideline_title"])],
                    question=str(record["question_stem"]),
                    formats={
                        name: _format(rows[item_id], name, str(record["distractor_5"]))
                        for name, rows in variants.items()
                    },
                    answerable=record.get("question_type") != "hallucination",
                    reference_answer=str(record["correct_answer"]),
                    gold_evidence=[
                        Evidence(excerpt=excerpt, page=_first_page(record.get("guideline_page")))
                    ]
                    if excerpt
                    else [],
                    metadata=metadata,
                )
            )
    except (KeyError, ValidationError) as error:
        raise InvalidInputError(f"Unexpected cpgQA-DE record: {error}") from error
    return items


def import_jsonl(path: Path) -> list[Item]:
    items: list[Item] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = Item.model_validate_json(line)
        except ValidationError as error:
            raise InvalidInputError(f"{path} line {number}: {error}") from error
        if item.id in seen:
            raise InvalidInputError(f"{path} line {number}: duplicate item id '{item.id}'")
        seen.add(item.id)
        items.append(item)
    return items
