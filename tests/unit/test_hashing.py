from pathlib import Path

from grl.hashing import sha256_file, stable_hash


def test_stable_hash_ignores_key_order():
    assert stable_hash({"a": 1, "b": [1, 2]}) == stable_hash({"b": [1, 2], "a": 1})


def test_stable_hash_differs_for_different_values():
    assert stable_hash({"a": 1}) != stable_hash({"a": 2})


def test_stable_hash_length_is_configurable():
    assert len(stable_hash({"a": 1}, length=8)) == 8
    assert len(stable_hash({"a": 1})) == 16


def test_sha256_file_matches_known_digest(tmp_path: Path):
    path = tmp_path / "f.txt"
    path.write_bytes(b"abc")
    assert sha256_file(path) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
