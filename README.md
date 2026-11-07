# Guideline RAG Lab

A research platform for evaluating language models on questions grounded in clinical practice guidelines. Import guideline PDFs, build retrieval indexes, and run experiments that combine models, retrieval strategies and mitigations. Research use only; not for clinical decisions.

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
- Exit codes: `0` success, `1` failure, `2` invalid input, `3` run finished with failed trials.
- `--workspace` (or `GRL_WORKSPACE`) selects the workspace; otherwise the nearest parent directory containing `grl.yaml` is used.
- Commands that write accept `--dry-run`.
- Index ids can be shortened to any unique prefix.

## Commands

| Command | Purpose |
|---|---|
| `grl init`, `grl doctor` | Create a workspace; check dependencies, workspace and disk |
| `grl corpus import / list / show / inspect` | Import PDFs (Docling extraction) and manage corpora |
| `grl guideline list / show / page` | Inspect imported guidelines and extracted page text |
| `grl index build / list / inspect / search / chunk` | Chunk a corpus, build a BM25, dense (sentence-transformers) or hybrid (reciprocal rank fusion) index, and query it |
| `grl models add / list / show / check` | Register OpenAI-compatible endpoints and check they answer |
| `grl dataset import / list / show / split / map-evidence` | Import cpgQA-DE or JSONL items, split dev/test, locate gold evidence |
| `grl prompts list / show` | Inspect versioned prompt templates |
| `grl mitigations list` | List mitigations and their settings |
| `grl ask` | Run one item through one model and print the full trace |
| `grl run plan / start / list / status / trials` | Expand and run experiments; completed trials are reused |
| `grl trace show` | Show every stage of one trial |
| `grl judge` | Score open answers with an LLM judge; judged trials are reused |
| `grl review create / list / status / export` | Blinded physician review sets, progress, agreement and ratings |
| `grl serve` | Start the API for the dashboard |
| `grl compare` | Paired comparison of two conditions on the same items (exact McNemar test) |
| `grl report` | Accuracy with 95% Wilson intervals, grouped by model, condition or item metadata; `--retrieval` adds hit rate, MRR and gold-span recall |

An experiment is a YAML file:

```yaml
name: baseline
dataset: cpgqa-de
split: test
indexes:
  bm25: 0f0c031b
  dense: 7a3e91c2
models: [tier=edge, gemma-4-31b]
conditions:
  closed_book: {context: none, format: mcq4}
  bm25_k5: {context: search, index: bm25, top_k: 5, format: mcq6, prompt: mcq_de_direct_v1}
  dense_k5: {context: search, index: dense, top_k: 5, format: mcq6}
  oracle: {context: oracle, index: bm25, format: mcq6}
```

Conditions can chain mitigations, applied in order (`grl mitigations list` shows all settings):

```yaml
  reranked: {context: search, index: bm25, top_k: 20, format: mcq6,
             mitigations: [{name: rerank, keep: 5}]}
  filtered: {context: search, index: bm25, top_k: 10, format: mcq6,
             mitigations: [{name: nli_filter, threshold: 0.5, min_keep: 1}]}
  cautious: {context: search, index: bm25, top_k: 5, format: mcq6,
             mitigations: [{name: abstention, mode: threshold, threshold: 0.6}]}
```

| Mitigation | Stage | Effect |
|---|---|---|
| `rerank` | after retrieval | Cross-encoder (default `BAAI/bge-reranker-v2-m3`) reorders candidates and keeps the top `keep` |
| `nli_filter` | after retrieval | Multilingual NLI model drops passages whose entailment probability is below `threshold` |
| `compression` | after retrieval | An extra model call summarises the passages; the summary replaces them |
| `abstention` | prompt / after generation | `instruction`: tells the model to choose the "I don't know" option when unsure; `threshold`: switches answers whose token probability is below `threshold` to that option (needs logprobs from the server) |
| `citation` | prompt / after generation | Asks for passage numbers in brackets and records which chunks were cited |

Every stage is stored in the trial trace. `grl report --retrieval` reports gold-evidence recall both for the raw retrieval and for the final context after mitigations, and the report includes coverage and selective accuracy for abstention.

Multi-turn conditions put earlier questions with their gold answers in front of the current one, to measure degradation with conversation length:

```yaml
  history5: {context: search, index: bm25, top_k: 5, format: mcq6,
             history: {turns: 5, source: same_guideline, query: question}}
```

`source: any` draws earlier turns from any guideline; `query: history` sends the whole conversation to the retriever instead of only the current question.

Open answers use `format: open` with an open prompt (`open_de_v1`); the model answers in free text and `grl judge` scores the answers against the reference answer and gold evidence:

```sh
uv run grl judge <run-id> --judge gemma-4-31b --rubric judge_de_v1
uv run grl report <run-id> --judge gemma-4-31b --by model,condition
```

The judge returns a verdict (correct, partially correct, incorrect, abstained) and whether the answer contains unsupported clinical claims; reports count partially correct as wrong and include the number of answers with unsupported claims. A cloud judge needs `--allow-cloud` and `allow_cloud: true` in `grl.yaml`.

`context: oracle` gives the model the chunks that overlap the item's gold evidence (run `grl dataset map-evidence` first); items without mapped evidence are skipped for that condition and listed by `grl run plan`.

Models are registered from YAML (`grl models add models.yaml`):

```yaml
qwen3.5-4b:
  base_url: http://127.0.0.1:8080/v1
  model: qwen3.5-4b-q4_k_m
  tier: edge
  family: qwen
  params_b: 4.7
  decoding: {temperature: 0, seed: 7, max_tokens: 512}
```

Endpoints marked `locality: local` (the default) must be on a loopback or private address. Cloud endpoints need `allow_cloud: true` in both `grl.yaml` and the experiment.

## Dashboard

`grl serve` starts the API on `127.0.0.1:8000` (use `--public` to listen on other addresses; there is no login). The read-only Next.js dashboard in [`web/`](web/) shows the state of the workspace and the results; all operations stay in the CLI:

- **Overview:** counts, benchmark readiness checklist and recent runs.
- **Guidelines, Indexes, Models, Datasets:** extraction statistics with a page viewer, chunking and retrieval settings, models by tier, splits and gold-evidence coverage.
- **Runs:** progress, accuracy charts with 95% intervals, results table, trials and full traces.
- **Analysis:** across selected runs, accuracy by model and condition, accuracy by model size, a heatmap, and paired mitigation comparisons with McNemar tests.
- **Playground:** ask a model a question with any index and mitigations.

Physician review sets are created and analysed from the CLI (a reviewer-facing app is planned separately):

```sh
uv run grl review create <run-id> --name "Pilot" --sample 50 --overlap 0.2
uv run grl review status pilot
uv run grl review export pilot --format csv > ratings.csv
```

## Development

```sh
uv run pytest -q
uv run pytest -q --run-slow
uv run ruff format . && uv run ruff check .
npm --prefix web test && npm --prefix web run lint && npm --prefix web run format:check
```

`--run-slow` also runs Docling and the real reranker and NLI models.
