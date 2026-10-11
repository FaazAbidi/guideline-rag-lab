from pathlib import Path

import pytest

from grl.errors import GrlError, NotFoundError
from grl.workspace import Workspace


def test_init_creates_settings_and_directories(tmp_path: Path):
    ws = Workspace.init(tmp_path / "ws")
    assert (ws.root / "grl.yaml").is_file()
    assert ws.guidelines_dir.is_dir()
    assert ws.corpora_dir.is_dir()
    assert ws.indexes_dir.is_dir()
    assert ws.settings.allow_cloud is False


def test_init_refuses_existing_workspace(tmp_path: Path):
    Workspace.init(tmp_path)
    with pytest.raises(GrlError):
        Workspace.init(tmp_path)


def test_open_reads_settings(tmp_path: Path):
    Workspace.init(tmp_path)
    assert Workspace.open(tmp_path).root == tmp_path.resolve()


def test_open_missing_workspace_raises(tmp_path: Path):
    with pytest.raises(NotFoundError):
        Workspace.open(tmp_path)


def test_discover_walks_up_from_nested_directory(tmp_path: Path):
    Workspace.init(tmp_path)
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert Workspace.discover(nested).root == tmp_path.resolve()


def test_discover_without_workspace_raises(tmp_path: Path):
    with pytest.raises(NotFoundError):
        Workspace.discover(tmp_path)
