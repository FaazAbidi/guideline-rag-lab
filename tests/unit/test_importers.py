import json
from pathlib import Path

import pytest

from grl.datasets.importers import cpgqa_de_titles, import_cpgqa_de, import_jsonl
from grl.errors import InvalidInputError
from tests.support.cpgqa import GUIDELINE_MAP, write_cpgqa_de


def test_cpgqa_de_merges_main_file_and_option_variants(tmp_path: Path):
    items = import_cpgqa_de(write_cpgqa_de(tmp_path / "cpgqa"), GUIDELINE_MAP)
    first = items[0]
    assert first.id == "q1"
    assert first.guideline_key == "awmf-053-023@2.2"
    assert first.question.startswith("Was ist die häufigste Ursache")
    assert set(first.formats) == {"mcq4", "mcq5", "mcq6"}
    assert first.format("mcq4").options["B"] == "Brustwandsyndrom"
    assert first.format("mcq4").answer == "B"
    assert first.format("mcq6").abstain_label == "F"
    assert first.format("mcq5").abstain_label is None
    assert first.gold_evidence[0].excerpt == "Brustwandsyndrom 43-47 %"
    assert first.gold_evidence[0].page == 21
    assert first.metadata["context_type"] == "table"
    assert first.metadata["question_type"] == "knowledge"
    assert first.answerable is True


def test_error_detection_items_are_unanswerable_and_without_empty_evidence(tmp_path: Path):
    second = import_cpgqa_de(write_cpgqa_de(tmp_path / "cpgqa"), GUIDELINE_MAP)[1]
    assert second.answerable is False
    assert second.gold_evidence == []
    assert second.format("mcq5").answer == "E"
    assert second.metadata["guideline_page"] == "88-89"


def test_cpgqa_de_reports_unmapped_guidelines(tmp_path: Path):
    with pytest.raises(InvalidInputError, match="Exokrines Pankreaskarzinom"):
        import_cpgqa_de(write_cpgqa_de(tmp_path / "cpgqa"), {"Brustschmerz": "a@1"})


def test_cpgqa_de_requires_main_file(tmp_path: Path):
    with pytest.raises(InvalidInputError, match="cpgQA_DE_main.json"):
        import_cpgqa_de(tmp_path, GUIDELINE_MAP)


def test_cpgqa_de_accepts_wrapped_records(tmp_path: Path):
    directory = write_cpgqa_de(tmp_path / "cpgqa")
    main = directory / "cpgQA_DE_main.json"
    main.write_text(json.dumps({"data": json.loads(main.read_text())}))
    assert len(import_cpgqa_de(directory, GUIDELINE_MAP)) == 2


def test_jsonl_reads_items(tmp_path: Path):
    path = tmp_path / "items.jsonl"
    path.write_text(
        json.dumps(
            {
                "id": "u1",
                "guideline_key": "awmf-053-023@2.2",
                "question": "Welche Dosis?",
                "formats": {
                    "mcq6": {
                        "options": {"A": "1", "F": "weiß nicht"},
                        "answer": "F",
                        "abstain_label": "F",
                    }
                },
                "answerable": False,
            }
        )
        + "\n\n"
    )
    items = import_jsonl(path)
    assert [i.id for i in items] == ["u1"]
    assert items[0].answerable is False


def test_jsonl_reports_line_of_invalid_item(tmp_path: Path):
    path = tmp_path / "items.jsonl"
    path.write_text('{"id": "x"}\n')
    with pytest.raises(InvalidInputError, match="line 1"):
        import_jsonl(path)


def test_duplicate_ids_are_rejected(tmp_path: Path):
    line = json.dumps(
        {"id": "x", "question": "?", "formats": {"mcq4": {"options": {"A": "a"}, "answer": "A"}}}
    )
    path = tmp_path / "items.jsonl"
    path.write_text(f"{line}\n{line}\n")
    with pytest.raises(InvalidInputError, match="duplicate"):
        import_jsonl(path)


def test_cpgqa_de_titles_counts_questions_per_guideline(tmp_path: Path):
    assert cpgqa_de_titles(write_cpgqa_de(tmp_path / "c")) == {
        "Brustschmerz": 1,
        "Exokrines Pankreaskarzinom": 1,
    }
