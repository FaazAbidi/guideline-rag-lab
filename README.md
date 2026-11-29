# Guideline RAG Lab

[![CI](https://github.com/FaazAbidi/guideline-rag-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/FaazAbidi/guideline-rag-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Guideline RAG Lab (`grl`) is a research tool for testing how well language models answer questions about clinical practice guidelines when they are given passages from those guidelines (retrieval-augmented generation, RAG).

You give it guideline PDFs, a set of questions and one or more models. It extracts the text, builds a search index, sends every question to every model under the conditions you define, and stores every step so that you can compare the results and trace each answer back to the passages the model saw.

> **Research use only.** `grl` measures how models behave. It is not a medical device and must not be used to make clinical decisions.

## What it can do

- **Import guidelines.** Extract text from PDFs with [Docling](https://github.com/docling-project/docling), keeping pages, headings and tables.
- **Build search indexes.** Keyword search (BM25), neural search (sentence-transformers) or a hybrid of both, with optional section headers on every passage.
- **Run experiments.** Combine models, retrieval settings and mitigations (reranking, filtering, compression, abstention, citations) in one YAML file. Runs can be resumed, and finished answers are reused.
- **Analyse results.** Accuracy with confidence intervals, paired comparisons between conditions, retrieval quality, and full traces of every answer.
- **Look at it in a dashboard.** A read-only web app shows guidelines, indexes, runs and analyses.

Models are reached through any OpenAI-compatible server, such as [Ollama](https://ollama.com) or [llama.cpp](https://github.com/ggml-org/llama.cpp). By default only local endpoints are allowed, so guideline text and questions stay on your machine.

**Scope.** The text processing (stemming and stop words), the prompt templates and the dataset importer are built for German guidelines and the cpgQA-DE benchmark. Other languages and datasets work through the generic JSONL format, but need their own prompts and index settings.

## Contents

- [Installation](#installation)
- [Tutorial: your first experiment](#tutorial-your-first-experiment)
- [Experiments in detail](#experiments-in-detail)
- [The dashboard](#the-dashboard)
- [Command reference](#command-reference)
- [Contributing](#contributing)
- [Citing](#citing)
- [License](#license)

## Installation

You need Python 3.11, 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/). The dashboard additionally needs Node.js 22.

```sh
git clone https://github.com/FaazAbidi/guideline-rag-lab.git
cd guideline-rag-lab
uv sync
uv run grl --help
```

Check that everything is in place:

```sh
uv run grl doctor
```

The first import and the first neural index download models from Hugging Face, so the first run needs an internet connection and some disk space.

## Tutorial: your first experiment

This walkthrough takes you from a PDF to a first result. Each step builds on the previous one.

### 1. Create a workspace

A workspace is a folder that holds everything `grl` produces: extracted guidelines, indexes, datasets and results.

```sh
uv run grl init ~/grl-workspace
export GRL_WORKSPACE=~/grl-workspace
```

With `GRL_WORKSPACE` set, every command uses this workspace. You can also pass `--workspace` to a command, or run commands from inside the folder.

### 2. Import guidelines

Describe your guidelines in a small manifest file, `corpus.yaml`. Paths are relative to the manifest.

```yaml
corpus: my-corpus
guidelines:
  - file: pdfs/053-023l_S3_Brustschmerz.pdf
    guideline_id: awmf-053-023
    version: "2.2"
    title: Brustschmerz – primärärztliche Versorgung
    specialty: general_medicine
```

Then import it and look at what was extracted:

```sh
uv run grl corpus import --manifest corpus.yaml
uv run grl corpus inspect my-corpus
uv run grl guideline page awmf-053-023@2.2 5
```

### 3. Build a search index

The index splits each guideline into passages of a fixed number of tokens and makes them searchable:

```sh
uv run grl index build --corpus my-corpus --size 500 --overlap 50
uv run grl index search <index-id> "Dauer der adjuvanten Chemotherapie" --top-k 5
```

The build prints the index id. You can shorten it to any unique prefix, for example `0f0c`.

Useful options:

| Option | What it does |
|---|---|
| `--retriever bm25` | Keyword search with German stemming and stop words (the default). |
| `--retriever dense` | Neural search with a sentence-transformers model (default `intfloat/multilingual-e5-large`). |
| `--retriever hybrid` | Both, combined by reciprocal rank fusion (k = 60). |
| `--headers` | Starts every passage with the guideline title and the numbered heading path of its section, for example `<title> › 4 Diagnostik › 4.2 Labor`. The path is built from the heading numbers (4.2 lies under 4). |
| `--figures NAME` | Inserts text descriptions of figures before the text is split. They are read from `figures-NAME.json` in each guideline's folder in the workspace (`guidelines/<key>/`): a list of `{"index": <position>, "page": <page>, "text": "<description>"}`. Guidelines without the file are indexed unchanged. |

Building the same settings again reuses the existing index.

### 4. Add questions

`grl` reads the [cpgQA-DE](#citing) benchmark directly, or your own questions as JSON Lines, one item per line:

```json
{"id": "q1", "guideline_key": "awmf-053-023@2.2", "question": "Welcher Test wird bei Verdacht auf ... empfohlen?", "formats": {"mcq4": {"options": {"A": "...", "B": "...", "C": "...", "D": "..."}, "answer": "B"}}, "gold_evidence": [{"excerpt": "Bei Verdacht auf ... soll ...", "page": 12}]}
```

```sh
uv run grl dataset import items.jsonl --name my-questions --format jsonl
uv run grl dataset split my-questions --dev 0.2 --seed 7
uv run grl dataset map-evidence my-questions --corpus my-corpus
```

`split` sets aside development questions for tuning settings, so that the test questions stay untouched. `map-evidence` finds each gold excerpt in the guideline text; this is needed for retrieval metrics and for the `oracle` condition, which gives the model the passage that contains the answer.

For cpgQA-DE, point the importer at the folder with the four JSON files and give it a YAML file that maps each guideline title in the benchmark to a guideline key in your corpus:

```sh
uv run grl dataset import ./cpgQA-DE --name cpgqa-de --format cpgqa-de --guideline-map map.yaml
```

### 5. Register a model

Start a local OpenAI-compatible server (for example `ollama serve`), then describe the model in `models.yaml`:

```yaml
qwen3.5-4b:
  base_url: http://127.0.0.1:11434/v1
  model: qwen3.5:4b
  tier: edge
  family: qwen
  params_b: 4.7
  decoding: {temperature: 0, seed: 7, max_tokens: 512}
```

```sh
uv run grl models add models.yaml
uv run grl models check qwen3.5-4b
```

Before running a whole experiment, try one question and look at every step, from the retrieved passages to the parsed answer:

```sh
uv run grl ask --model qwen3.5-4b --dataset my-questions --item q1 --index 0f0c --top-k 5
```

### 6. Run an experiment

An experiment is a YAML file that lists the models and the conditions to compare. This one compares answering without guideline text (closed book) with answering from the top five search results:

```yaml
name: first-experiment
dataset: my-questions
split: test
indexes:
  bm25: 0f0c
models: [qwen3.5-4b]
conditions:
  closed_book: {context: none, format: mcq4}
  bm25_k5: {context: search, index: bm25, top_k: 5, format: mcq4}
```

```sh
uv run grl run plan first-experiment.yaml
uv run grl run start first-experiment.yaml
```

`run plan` shows how many answers will be requested without running anything. If a run stops, start it again: finished answers are kept and only the missing ones are requested.

### 7. Look at the results

```sh
uv run grl run list
uv run grl report <run-id> --by model,condition
uv run grl compare <run-id> --a closed_book --b bm25_k5
uv run grl run trials <run-id> --outcome wrong
uv run grl trace show <trial-key>
```

`report` gives the accuracy of each model and condition with 95 % intervals; `--retrieval` adds how often the search found the gold passage. `compare` tests whether two conditions differ on the same questions. `run trials` lists individual answers with their keys, and `trace show` displays every stage of one of them.

## Experiments in detail

### Conditions

Each condition says where the model's context comes from (`context`) and how the question is asked (`format`):

| `context` | The model sees |
|---|---|
| `none` | Only the question. |
| `search` | The top `top_k` passages from an index. |
| `oracle` | The passages that contain the gold evidence. Questions without mapped evidence are skipped and listed by `grl run plan`. |

`format` is a multiple-choice format such as `mcq4` or `mcq6` (taken from the dataset), or `open` for free-text answers. `prompt` selects a prompt template; `grl prompts list` shows them.

### Mitigations

Mitigations change the pipeline to make answers more reliable. A condition can chain several; they are applied in order:

```yaml
  reranked: {context: search, index: bm25, top_k: 20, format: mcq6,
             mitigations: [{name: rerank, keep: 5}]}
  cautious: {context: search, index: bm25, top_k: 5, format: mcq6,
             mitigations: [{name: abstention, mode: threshold, threshold: 0.6}]}
```

| Mitigation | When it acts | What it does |
|---|---|---|
| `rerank` | after search | A cross-encoder (default `BAAI/bge-reranker-v2-m3`) reorders the candidates and keeps the best `keep`. |
| `nli_filter` | after search | A multilingual NLI model removes passages that do not support the question. |
| `compression` | after search | An extra model call summarises the passages; the summary replaces them. |
| `abstention` | prompt or after answering | `instruction` tells the model to answer "I don't know" when unsure; `threshold` turns answers with low token probability into that answer (the server must return log probabilities). |
| `citation` | prompt and after answering | Asks the model to cite passage numbers and records which passages it cited. |

`grl mitigations list` shows every setting.

### Open answers and LLM judges

With `format: open` and an open prompt (`open_de_v1`), models answer in free text. A judge model then scores the answers against the reference answer and the gold evidence:

```sh
uv run grl judge <run-id> --judge gemma-4-31b --rubric judge_de_v1
uv run grl report <run-id> --judge gemma-4-31b
```

### Multi-turn conditions

To measure whether answers get worse in longer conversations, earlier questions and their answers can be placed before the current one:

```yaml
  history5: {context: search, index: bm25, top_k: 5, format: mcq6,
             history: {turns: 5, source: same_guideline, query: question}}
```

### Physician review

Answers can be exported for blinded review by physicians, and the ratings collected back:

```sh
uv run grl review create <run-id> --name "Pilot" --sample 50 --overlap 0.2
uv run grl review status pilot
uv run grl review export pilot --format csv > ratings.csv
```

### Cloud models

Endpoints are `locality: local` by default and must be on a loopback or private address. To use a cloud API, set `locality: cloud` and `api_key_env` (the name of the environment variable holding the key) on the model, and `allow_cloud: true` in both `grl.yaml` and the experiment. Think about data protection before sending guideline text or questions to a cloud service.

## The dashboard

The dashboard is a read-only Next.js app in [`web/`](web/). It shows the state of the workspace and the results; all changes are made with the CLI.

```sh
uv run grl serve                     # API on http://127.0.0.1:8000
npm --prefix web ci
npm --prefix web run dev             # dashboard on http://localhost:3000
```

Set `GRL_API_URL` if the API runs elsewhere. The API has no login, so it only listens on your own machine unless you pass `--public`.

Pages: **Overview** (counts, readiness checklist, recent runs), **Guidelines**, **Indexes**, **Models**, **Datasets**, **Runs** (progress, accuracy charts, trials and traces), **Analysis** (comparisons across runs) and **Playground** (ask a model one question).

## Command reference

Every command has `--help` with an example. All commands work without prompts, so they can be scripted:

- `--json` prints one JSON document to stdout; errors look like `{"error": {"code": "not_found", "message": "…"}}`.
- Exit codes: `0` success, `1` failure, `2` invalid input, `3` run finished with failed answers.
- Commands that write accept `--dry-run`.

| Command | Purpose |
|---|---|
| `grl init`, `grl doctor` | Create a workspace; check dependencies, workspace and disk |
| `grl corpus import / list / show / inspect` | Import PDFs and manage corpora |
| `grl guideline list / show / page` | Inspect imported guidelines and their page text |
| `grl index build / list / inspect / search / chunk` | Build and query search indexes |
| `grl models add / list / show / check` | Register model endpoints and check that they answer |
| `grl dataset import / list / show / split / map-evidence` | Import questions, split them and locate gold evidence |
| `grl prompts list / show` | Inspect the versioned prompt templates |
| `grl mitigations list` | List mitigations and their settings |
| `grl ask` | Run one question through one model and print the full trace |
| `grl run plan / start / list / status / trials` | Plan, run and inspect experiments |
| `grl trace show` | Show every stage of one answer |
| `grl report` | Accuracy with 95 % Wilson intervals, by model, condition or question metadata |
| `grl compare` | Paired comparison of two conditions (exact McNemar test) |
| `grl judge` | Score open answers with an LLM judge |
| `grl review create / list / status / export` | Blinded physician review sets |
| `grl serve` | Start the API for the dashboard |

The architecture and design decisions are described in [docs/design.md](docs/design.md).

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to set up a development environment, run the tests and open a pull request. To report a security problem, follow [SECURITY.md](SECURITY.md).

## Citing

If you use `grl` in your research, please cite it; GitHub shows the details under "Cite this repository" (from [CITATION.cff](CITATION.cff)).

`grl` was developed for an MSc thesis at Frankfurt University of Applied Sciences on the reliability of small, locally run language models for German clinical guidelines. The questions used there come from the cpgQA-DE benchmark, whose authors ask that it be used for evaluation only.

## License

`grl` is released under the [MIT License](LICENSE). Guideline PDFs, benchmark data and downloaded models are not part of this repository and keep their own licences.
