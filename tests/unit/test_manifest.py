from pathlib import Path

import pytest

from grl.corpus.manifest import load_manifest
from grl.errors import InvalidInputError


def write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def test_manifest_resolves_files_relative_to_itself(tmp_path: Path):
    (tmp_path / "pdfs").mkdir()
    manifest = load_manifest(
        write(
            tmp_path / "corpus.yaml",
            """
corpus: cpgqa-de-10
guidelines:
  - file: pdfs/a.pdf
    guideline_id: awmf-053-023
    version: "2.2"
    title: Brustschmerz
    specialty: general_medicine
""",
        )
    )
    assert manifest.corpus == "cpgqa-de-10"
    entry = manifest.guidelines[0]
    assert entry.file == (tmp_path / "pdfs" / "a.pdf").resolve()
    assert entry.meta.key == "awmf-053-023@2.2"
    assert entry.meta.specialty == "general_medicine"


def test_numeric_versions_are_read_as_text(tmp_path: Path):
    manifest = load_manifest(
        write(
            tmp_path / "m.yaml",
            "corpus: c\nguidelines:\n  - {file: a.pdf, guideline_id: a, version: 2.10}\n",
        )
    )
    assert manifest.guidelines[0].meta.version == "2.10"


@pytest.mark.parametrize(
    "text",
    [
        "corpus: c\n",
        "guidelines: []\n",
        "corpus: c\nguidelines:\n  - {guideline_id: a, version: '1'}\n",
        "corpus: c\nguidelines:\n  - {file: a.pdf, guideline_id: 'A B', version: '1'}\n",
        "- not a mapping\n",
        "corpus: [unclosed\n",
    ],
)
def test_invalid_manifests_are_rejected(tmp_path: Path, text: str):
    with pytest.raises(InvalidInputError):
        load_manifest(write(tmp_path / "m.yaml", text))


def test_missing_manifest_is_rejected(tmp_path: Path):
    with pytest.raises(InvalidInputError):
        load_manifest(tmp_path / "missing.yaml")


def test_manifest_reads_homepage_url(tmp_path: Path):
    manifest = load_manifest(
        write(
            tmp_path / "m.yaml",
            "corpus: c\nguidelines:\n  - {file: a.pdf, guideline_id: a, version: '1', "
            "homepage_url: 'https://register.awmf.org/de/leitlinien/detail/053-023'}\n",
        )
    )
    assert manifest.guidelines[0].meta.homepage_url.endswith("053-023")
