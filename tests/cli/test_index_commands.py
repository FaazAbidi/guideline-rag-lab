from pathlib import Path

from tests.cli.conftest import Invoke, payload


def build(invoke: Invoke, *extra: str) -> dict:
    return payload(
        invoke(
            "index",
            "build",
            "--corpus",
            "test",
            "--size",
            "8",
            "--overlap",
            "2",
            "--tokenizer",
            "words",
            "--json",
            *extra,
        )
    )


def setup(invoke: Invoke, workspace_dir: Path, manifest: Path) -> None:
    invoke("init", str(workspace_dir))
    invoke("corpus", "import", "--manifest", str(manifest))


def test_build_then_rebuild(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    first = build(invoke)
    assert first["status"] == "built"
    assert first["index"]["chunk_count"] > 0
    assert build(invoke)["status"] == "exists"


def test_build_dry_run_reports_id_without_building(
    invoke: Invoke, workspace_dir: Path, manifest: Path
):
    setup(invoke, workspace_dir, manifest)
    planned = build(invoke, "--dry-run")
    assert planned["status"] == "planned"
    assert payload(invoke("index", "list", "--json"))["indexes"] == []
    assert build(invoke)["index"]["id"] == planned["index_id"]


def test_list_and_inspect(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    index_id = build(invoke)["index"]["id"]
    assert [i["id"] for i in payload(invoke("index", "list", "--json"))["indexes"]] == [index_id]
    inspected = payload(invoke("index", "inspect", index_id[:6], "--json"))
    assert inspected["index"]["spec"]["chunker"]["size"] == 8
    assert set(inspected["chunks_per_guideline"]) == {"awmf-053-023@2.2", "awmf-032-010ol@3.1"}


def test_search_returns_ranked_chunks(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    index_id = build(invoke)["index"]["id"]
    data = payload(
        invoke(
            "index", "search", index_id, "Chemotherapie Pankreaskarzinom", "--top-k", "2", "--json"
        )
    )
    first = data["results"][0]
    assert first["rank"] == 1
    assert first["chunk"]["guideline_key"] == "awmf-032-010ol@3.1"
    assert "Chemotherapie" in first["chunk"]["text"]


def test_search_human_output(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    index_id = build(invoke)["index"]["id"]
    assert "awmf-053-023@2.2" in invoke("index", "search", index_id, "EKG Brustschmerz").stdout


def test_chunk_command_shows_one_chunk(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    index_id = build(invoke)["index"]["id"]
    hit = payload(invoke("index", "search", index_id, "EKG", "--json"))["results"][0]
    data = payload(invoke("index", "chunk", index_id, hit["chunk"]["id"], "--json"))
    assert data["chunk"] == hit["chunk"]


def test_invalid_chunker_settings(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    data = payload(
        invoke(
            "index",
            "build",
            "--corpus",
            "test",
            "--size",
            "4",
            "--overlap",
            "4",
            "--json",
            expect=2,
        )
    )
    assert data["error"]["code"] == "invalid_input"


def test_unknown_index(invoke: Invoke, workspace_dir: Path):
    invoke("init", str(workspace_dir))
    assert (
        payload(invoke("index", "inspect", "abc", "--json", expect=1))["error"]["code"]
        == "not_found"
    )


def test_build_and_search_dense_and_hybrid_indexes(
    invoke: Invoke, workspace_dir: Path, manifest: Path
):
    setup(invoke, workspace_dir, manifest)
    for retriever in ("dense", "hybrid"):
        built = build(invoke, "--retriever", retriever)
        assert built["index"]["spec"]["retriever"]["name"] == retriever
        results = payload(
            invoke(
                "index", "search", built["index"]["id"], "Chemotherapie Pankreaskarzinom", "--json"
            )
        )["results"]
        assert results[0]["chunk"]["guideline_key"] == "awmf-032-010ol@3.1"


def test_dense_options_change_the_index(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    first = build(invoke, "--retriever", "dense")["index"]
    second = build(
        invoke,
        "--retriever",
        "dense",
        "--embedding-model",
        "BAAI/bge-m3",
        "--query-prefix",
        "",
        "--passage-prefix",
        "",
    )["index"]
    assert first["id"] != second["id"]
    assert second["spec"]["retriever"]["model"] == "BAAI/bge-m3"
