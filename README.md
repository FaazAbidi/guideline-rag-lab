# Guideline RAG Lab

A research platform for evaluating language models on questions grounded in clinical practice guidelines. Import guideline PDFs, build retrieval indexes, and (soon) run experiments that combine models, retrieval strategies and mitigations. Research use only; not for clinical decisions.

The design is in [docs/design.md](docs/design.md).

## Install

Requires Python 3.11–3.13 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run grl --help
```

## Quick start

```sh
uv run grl init ~/grl-workspace
export GRL_WORKSPACE=~/grl-workspace

uv run grl corpus import --manifest corpus.yaml
uv run grl corpus inspect my-corpus
uv run grl index build --corpus my-corpus --size 500 --overlap 50
uv run grl index search <index-id> "Dauer der adjuvanten Chemotherapie" --top-k 5
```

A manifest lists a corpus and its guideline PDFs; paths are relative to the manifest:

```yaml
corpus: my-corpus
guidelines:
  - file: pdfs/053-023l_S3_Brustschmerz.pdf
    guideline_id: awmf-053-023
    version: "2.2"
    title: Brustschmerz – primärärztliche Versorgung
    specialty: general_medicine
```

## CLI conventions

- Commands never prompt; all input comes from arguments, options or environment variables.
- `--json` prints exactly one JSON document to stdout. Errors in JSON mode look like `{"error": {"code": "not_found", "message": "…"}}`.
- Exit codes: `0` success, `1` failure, `2` invalid input.
- `--workspace` (or `GRL_WORKSPACE`) selects the workspace; otherwise the nearest parent directory containing `grl.yaml` is used.
- Commands that write accept `--dry-run`.
- Index ids can be shortened to any unique prefix.

## Commands

| Command | Purpose |
|---|---|
| `grl init`, `grl doctor` | Create a workspace; check dependencies, workspace and disk |
| `grl corpus import / list / show / inspect` | Import PDFs (Docling extraction) and manage corpora |
| `grl guideline list / show / page` | Inspect imported guidelines and extracted page text |
| `grl index build / list / inspect / search / chunk` | Chunk a corpus, build a BM25 index, and query it |

## Development

```sh
uv run pytest -q                 # fast tests
uv run pytest -q --run-slow      # also runs Docling on a generated PDF
uv run ruff format . && uv run ruff check .
```
