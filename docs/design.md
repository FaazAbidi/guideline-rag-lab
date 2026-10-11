# Guideline RAG Lab — design

Status: draft for review, 11 October 2026.
Owner: Syed Hasan Faaz Abidi.

## 1. Purpose

Guideline RAG Lab is a research platform for testing language models on questions grounded in clinical practice guidelines. It lets a researcher import guidelines, connect local or cloud models, combine retrieval and mitigation strategies, run experiments over a benchmark, and score the results. Physicians can later review model answers in a web interface.

Its first job is to run the master's thesis experiments ("Reliability of Edge-Model RAG for German Clinical Guidelines"): 13 locally run models (3–31B), retrieval conditions, mitigations, and conversation-history lengths over cpgQA-DE and its 10 AWMF guidelines. Thesis decisions live in the thesis repository (`05-thesis-work/protocol/`). This repository holds the tool, not the study protocol.

### Goals

1. **Swappable parts.** Models, retrievers, mitigations, prompts, and evaluators are plugins selected by name in a config file.
2. **Experiments as config.** An experiment is a YAML file that expands into a matrix of conditions. Running it needs no code changes.
3. **CLI first.** Everything the platform does is available from a non-interactive CLI that a human or an AI agent can drive, with machine-readable output.
4. **Reproducible and auditable.** Every answer can be traced to the exact model, prompt, retrieved passages, mitigation outputs, corpus version, and code version that produced it.
5. **Resumable.** Long runs survive crashes and restarts without repeating finished work.
6. **Local by default.** Nothing leaves the machine unless a cloud endpoint is explicitly enabled.

### Non-goals

- Clinical decision support. The platform is a research tool and must say so in the UI.
- Patient data. Only public guidelines and research datasets are processed.
- User accounts, multi-tenant hosting, or production deployment before the thesis is submitted.
- Model training. LoRA adapters are trained outside the platform and loaded as model variants.

## 2. Users

| User | Interface | Needs |
|---|---|---|
| Researcher | CLI, later web | Import guidelines, define and run experiments, compare results |
| AI agent | CLI | Discover options, run experiments, read results as JSON, no interactive prompts |
| Physician reviewer (later) | Web | Rate anonymised model answers against guideline evidence |

## 3. Architecture

```
                 ┌──────────────┐        ┌──────────────────────────┐
                 │  CLI (Typer) │        │ Web app (FastAPI, later) │
                 └──────┬───────┘        └────────────┬─────────────┘
                        └──────────────┬──────────────┘
                                       ▼
┌──────────────────────────── core library ───────────────────────────────┐
│ corpus        PDF → pages → chunks → indexes (BM25, dense)              │
│ datasets      importers → items with gold evidence and splits           │
│ client        OpenAI-compatible client (local or cloud endpoints)       │
│ pipeline      query → retrieve → mitigate → prompt → generate → post    │
│ runner        experiment config → trials → cache/resume → traces        │
│ evaluation    scorers → metrics → aggregates with confidence intervals  │
│ review        review tasks and ratings (used by the web app)            │
│ store         workspace on disk: SQLite + content-addressed artifacts   │
└─────────────────────────────────────────────────────────────────────────┘
```

The CLI and the web app are thin layers over the core library. Neither contains logic the other lacks.

## 4. Core concepts

| Concept | Meaning | Identity |
|---|---|---|
| **Guideline** | One guideline document version, e.g. AWMF 053-023 v2.2 | `guideline_id` (e.g. `awmf-053-023`) + `version` + file SHA-256 |
| **Page** | Extracted text of one PDF page | guideline + page number |
| **Corpus** | A named set of guidelines | name + hash of member file hashes |
| **Chunk** | A span of text cut from a guideline by a chunker | hash of (file SHA, chunker config, start offset) |
| **Index** | Chunks plus a retrieval structure (BM25, dense vectors) | hash of (corpus, chunker config, index config) |
| **Dataset** | A set of items, e.g. cpgQA-DE | name + version + file hashes |
| **Item** | One question with options, answer, gold evidence, and metadata | dataset + item ID |
| **Model spec** | A model plus how to call it: endpoint, locality, model ID, revision, quantization, decoding settings | name, hashed over all fields |
| **Condition** | One pipeline configuration: retriever, mitigations, prompt template, history setting | hashed over all fields |
| **Experiment** | A config that expands into model specs × conditions × items | name + config hash |
| **Run** | One execution of an experiment | run ID; links to code version and data hashes |
| **Trial** | One item answered by one model under one condition | hash of (model spec, condition, item, index, seed) |
| **Trace** | Everything a trial produced: query, ranked retrieval, mitigation outputs, final prompt, raw output, parsed answer, timings | trial ID |
| **Score** | Output of one evaluator on one trial | trial ID + evaluator ID |
| **Review** | A physician's rating of one trial | trial ID + reviewer ID |

Hash-based identities make caching and resumption automatic: a trial with the same key is never run twice unless forced.

## 5. Corpus

### Import

`grl corpus import <pdf>... --guideline-id awmf-053-023 --version 2.2` copies the file into the workspace, records its SHA-256 and metadata, and extracts text page by page.

- **Text extraction uses Docling** (IBM, open source). Docling analyses the page layout, rebuilds tables as Markdown rows, and detects headings and recommendation boxes, which a plain text extractor flattens. It is slower than plain extraction and needs PyTorch models, but it runs once per guideline and results are cached. cpgQA-DE's authors also used Docling. The Docling version and its options are part of the index identity.
- Content inside images (flowcharts, figure-only tables) is not extracted. Items whose evidence is a figure are reported separately by `context_type`.
- `grl corpus inspect` reports extraction quality per guideline: pages, tables found, empty pages, and, once a dataset is mapped, the share of gold evidence that was found.
- Each page keeps its PDF page number so answers and gold evidence can be traced to a page.
- Metadata can come from a sidecar YAML: register number, title, version, date, specialty, source URL.

### Chunking

Chunkers are plugins with a config:

| Chunker | Behaviour |
|---|---|
| `tokens` | Fixed token windows with overlap (default 500/50, as in cpgQA-DE) |
| `sections` | Split on headings, then by size; keeps section titles in each chunk |
| `recommendations` | Keeps numbered recommendation boxes whole, with their grade and consensus strength |

Every chunk records guideline, page span, character offsets, and section path. Chunks never cross guideline boundaries.

### Indexes

| Retriever | Implementation |
|---|---|
| `bm25` | `bm25s` with German tokenisation (lower-casing, Snowball German stemming, stop words); config can switch stemming off |
| `dense` | Sentence-transformer embeddings (`multilingual-e5-large`, `bge-m3`) in a NumPy or FAISS index |
| `hybrid` | Reciprocal rank fusion of BM25 and dense, optional cross-encoder rerank |
| `oracle` | Returns the item's gold evidence chunks (diagnostic condition, not a deployable system) |
| `none` | Returns nothing (closed-book baseline) |

Indexes are built once per (corpus, chunker, retriever config) and cached.

### Gold evidence mapping

Datasets supply gold evidence as text excerpts and page numbers. `grl dataset map-evidence` locates each excerpt in the extracted text with fuzzy matching, stores canonical character spans, and reports items whose evidence cannot be found. Gold evidence is stored as spans, not chunk IDs, so it survives re-chunking; for each index it is projected onto the chunks that overlap it. This mapping also detects guideline-version mismatches.

## 6. Datasets

### Item schema

```yaml
id: cpgqa-de/017
guideline_id: awmf-053-023
question: "…"
options: {A: "…", B: "…", C: "…", D: "…"}
answer: B
variant_options:            # optional extra answer formats
  flawed: "E"               # "question is flawed"
  unknown: "F"              # "I don't know"
answerable: true
gold_evidence:
  - {excerpt: "…", page: 42}
metadata: {question_type: knowledge, context_type: recommendation_box, specialty: general_medicine}
split: test                 # dev | test
```

### Importers

- `cpgqa-de`: reads the main JSON and the 4/5/6-option files and merges them into the schema above. The dataset is evaluation-only (CC BY-SA 4.0); the platform marks it `trainable: false`.
- `neurovascular-qa`: Vach et al. open questions.
- `jsonl`: generic import for self-authored items, including unanswerable ones.

### Splits

Every dataset has a fixed, seeded dev/test split stored with the dataset. Prompt and threshold tuning (for example abstention thresholds) may only use `dev`. The runner refuses to tune on `test`.

## 7. Models

### Endpoints

GRL supports one kind of model endpoint: **OpenAI-compatible chat completion endpoints**. This covers llama.cpp `llama-server`, Ollama, LM Studio, vLLM, and any cloud service that offers the same API. Other APIs are out of scope.

Each model spec declares `locality: local | cloud`. A spec marked `local` must point at a loopback or private-network address. Cloud endpoints are disabled unless the workspace config sets `allow_cloud: true` and the experiment opts in. Each result records locality so cloud results can never be mixed into local-model results unnoticed. API keys come only from environment variables and are never written to disk.

### Model registry

`models.yaml` in the workspace lists model specs:

```yaml
qwen3.5-4b:
  locality: local
  base_url: http://127.0.0.1:8080/v1
  model: qwen3.5-4b-q4_k_m
  hf_repo: Qwen/Qwen3.5-4B
  hf_revision: 851bf6e806ef
  quantization: Q4_K_M
  runtime: llama.cpp b6xxx
  tier: edge
  family: qwen
  params_b: 4.7
  decoding: {temperature: 0, top_p: 1, seed: 7, max_tokens: 512}
  chat_template_kwargs: {enable_thinking: false}
  context_window: 16384
```

### Model servers

GRL does not start, stop, or manage model servers; it only calls endpoints that are already running. Starting `llama-server` (or another server) is the user's job: by hand on the Mac, or in a job script on a cluster, which starts the server, runs `grl run start` for that model, and stops the server. Runs can be filtered to one model (`--models`) for this.

`grl models check <name>` sends a test request and records the server-reported model and runtime details. LoRA variants are separate model specs that point to an adapter.

## 8. Pipeline

One trial runs these stages. Each mitigation hooks into one or more stages.

```
item ─► build query ─► retrieve ─► [post-retrieval mitigations] ─► assemble context
     ─► build prompt (template + history + context + question) ─► generate
     ─► [post-generation mitigations] ─► parse answer ─► trace
```

### Mitigation interface

```python
class Mitigation(Protocol):
    id: str
    config: BaseModel

    def before_retrieval(self, ctx: TrialContext) -> TrialContext: ...   # e.g. query rewriting
    def after_retrieval(self, ctx: TrialContext) -> TrialContext: ...    # e.g. NLI filter, rerank, compression
    def prompt_policy(self, ctx: TrialContext) -> TrialContext: ...      # e.g. citation-required, abstention instruction
    def after_generation(self, ctx: TrialContext) -> TrialContext: ...   # e.g. confidence-based abstention
```

Default methods pass the context through. Mitigations can be chained; their order is part of the condition identity. Every stage writes its input and output into the trace, so evidence loss can be located (for example, retrieved but removed by a filter).

Planned mitigations, matching the proposal:

| ID | Stage | Notes |
|---|---|---|
| `nli_filter` | after retrieval | Multilingual NLI/cross-encoder scores each chunk against the question; drops chunks below a threshold |
| `rerank` | after retrieval | Cross-encoder rerank of BM25 candidates |
| `compression` | after retrieval | Extra model call that summarises chunks before injection |
| `abstention` | prompt + after generation | "I don't know" option and/or a confidence threshold tuned on `dev` |
| `citation` | prompt | Requires the answer to cite chunk IDs; citations are checked |
| LoRA | model spec | Not a pipeline mitigation; a separate model variant |

### Conversation history

A condition can add prior turns: `history: {turns: 5, source: same_guideline, include_answers: model}`. Prior turns are other items answered earlier in the same simulated conversation. The history setting also controls what the retriever sees (`query_from: last_turn | full_history`), since retrieval drift from history is the mechanism Jung et al. reported.

### Prompts

Prompt templates are versioned Jinja files (`prompts/mcq_de_v1.j2`). The template name and content hash are part of the condition identity. Templates are German by default.

### Answer parsing

MCQ parsing extracts a single option letter with a strict pattern first, then a lenient fallback. The trace records which rule matched. Outputs with no valid letter are scored as `invalid`, never silently as wrong or as abstention.

## 9. Experiments

An experiment config expands into a matrix:

```yaml
name: baseline-v1
dataset: cpgqa-de
split: test
corpus: cpgqa-de-10
index: {chunker: tokens, size: 500, overlap: 50}
models: [qwen3.5-4b, gemma-4-e4b, ministral-3-3b]   # or a tag: tier=edge
conditions:
  closed_book: {retriever: none, prompt: mcq_de_v1}
  bm25_k5:     {retriever: bm25, top_k: 5, prompt: mcq_de_v1}
  dense_k5:    {retriever: dense, top_k: 5, prompt: mcq_de_v1}
  oracle:      {retriever: oracle, prompt: mcq_de_v1}
  bm25_nli:    {retriever: bm25, top_k: 10, mitigations: [{id: nli_filter, threshold: 0.5}], prompt: mcq_de_v1}
repeats: 1
evaluators: [mcq_accuracy, abstention, retrieval_recall, latency]
```

- `grl run plan` expands the matrix and prints trial counts, cached trials, and estimated time without running anything.
- Matrix filters (`--models`, `--conditions`, `--limit`, `--items`) allow pilots on a subset.
- An experiment can be staged: run baselines on all models, then mitigations on a named subset.

## 10. Runner

- **Execution.** A worker pool with a per-endpoint concurrency limit (a local llama.cpp server usually handles 1–4 parallel slots).
- **Caching and resume.** A trial is skipped if its key already has a completed trace. `--force` re-runs it. A crash loses at most the in-flight trials.
- **Determinism.** Temperature 0, fixed seed, and fixed item order by default. Repeated runs (`repeats > 1`) use derived seeds.
- **Timeouts and retries.** Per-request timeout with bounded retries on transport errors. Model errors are recorded as failed trials, not retried silently.
- **Measurements.** Time to first token, total latency, prompt and completion tokens per trial. Peak memory is sampled for local servers when the runtime exposes it, and hardware is recorded in the run manifest.
- **Manifest.** Each run stores the expanded config, model specs, git commit and dirty flag, package versions, corpus/index/dataset hashes, hostname, and hardware.

## 11. Evaluation

Evaluators run after generation and can be re-run without regenerating answers.

| Evaluator | Output |
|---|---|
| `mcq_accuracy` | correct / wrong / invalid / abstained per trial |
| `abstention` | Abstention rate; separate rates for answerable and unanswerable items |
| `retrieval_recall` | Gold evidence recall@k before and after mitigations; evidence completeness of the final context |
| `llm_judge` | For open answers: correctness, unsupported claims, and grounding, scored by a configured judge model with a versioned rubric. The judge is an ordinary model spec, so it can be local or cloud; a cloud judge needs `allow_cloud`. The judge model, its locality, and the rubric version are recorded with every score, and judge agreement with physician ratings is reported on the reviewed sample |
| `citation_check` | Whether cited chunks exist and contain support |
| `latency` | Distributions per model and condition |

`grl report` aggregates scores by any dimension (model, tier, family, condition, question type, guideline) with Wilson confidence intervals, and runs paired comparisons between conditions on the same items (McNemar test, paired bootstrap). Reports export as CSV, JSON, and Markdown for the thesis.

## 12. CLI

Command name: `grl`.

### Conventions

- Non-interactive. Every input comes from flags, config files, or environment variables. Commands never prompt.
- `--json` on every command prints one JSON document to stdout; logs go to stderr.
- Exit codes: `0` success, `1` failure, `2` invalid usage or config, `3` partial success (some trials failed).
- `--workspace` (or `GRL_WORKSPACE`) selects the workspace directory.
- `--dry-run` on every command that writes.
- `--help` on every command includes an example.
- Stable IDs in output so an agent can chain commands.

### Commands

```
grl init [path]                                  create a workspace
grl doctor                                       check dependencies, servers, disk

grl corpus import <pdf>... --guideline-id ID [--meta file.yaml]
grl corpus list | show <guideline> | pages <guideline> --page N
grl index build --corpus NAME --chunker tokens --size 500 --overlap 50 --retriever bm25
grl index list | inspect <index> | search <index> "query" --top-k 5

grl dataset import <source> --format cpgqa-de|neurovascular-qa|jsonl
grl dataset list | show <dataset> [--item ID] | split <dataset> --dev 0.2 --seed 7
grl dataset map-evidence <dataset> --corpus NAME  report unmatched gold evidence

grl models list | add <file.yaml> | check <name>

grl mitigations list                             available plugins and their config schema
grl prompts list | show <template>

grl ask --model M --condition C "question"       one-off trial, full trace printed
grl run plan <experiment.yaml>                   expand matrix, counts, estimate
grl run start <experiment.yaml> [--models ...] [--conditions ...] [--limit N]
grl run status [<run>] | list | cancel <run>
grl trace show <trial>                           every pipeline stage for one trial

grl eval <run> [--evaluators ...]
grl report <run>... --by model,condition [--format md|csv|json]
grl compare <run> --a COND --b COND              paired test on shared items

grl review export <run> --sample N --seed S      create a blinded review set
grl review import <file>                         import ratings
grl serve                                        start the web app (phase 3)
```

## 13. Web app (phase 3)

Built on FastAPI and the same core library, with a small frontend (server-rendered templates with htmx, or a minimal React app; decide at phase 3).

- **Playground.** Pick a model and condition, ask a question, see retrieved chunks, mitigation steps, and the answer side by side.
- **Guideline import.** Upload a PDF with metadata; shows extraction quality per page.
- **Runs.** List runs, view reports, open traces.
- **Physician review.** A blinded queue: question, model answer, and guideline evidence, without model name or condition. A rubric (correctness, safety, completeness, grounding) and free-text comments. Items appear in random order; a share of items is shown to two reviewers to measure inter-rater agreement.

Until the thesis is submitted, the web app runs locally (`127.0.0.1`) only. Remote access for physicians needs authentication, HTTPS, and a hosting decision; that is out of scope for now.

## 14. Storage

A workspace is a directory:

```
workspace/
  grl.yaml                  workspace settings (allow_cloud, default paths)
  models.yaml
  corpora/<name>/files/     original PDFs, named by SHA-256
  corpora/<name>/pages/     extracted text per page
  indexes/<index-hash>/     chunks.jsonl, bm25/, vectors/
  datasets/<name>/          items.jsonl, splits.json, evidence_spans.jsonl
  experiments/              experiment YAML files
  runs/<run-id>/            manifest.json, traces/*.jsonl.zst
  grl.sqlite                catalogue of runs, trials, scores, reviews
```

SQLite holds the catalogue and scores for fast queries. Large traces live in compressed JSONL files referenced from SQLite. Workspaces are not committed to git; the thesis repository stores experiment configs and exported reports.

## 15. Security and privacy

- Local endpoints only, unless cloud is explicitly enabled in two places (workspace and experiment).
- Endpoint allow-list; requests to hosts outside the allow-list fail.
- API keys only from environment variables; redacted from logs, traces, and manifests.
- Imported PDFs and datasets keep their license metadata; datasets marked `trainable: false` cannot be exported as training data.
- The web app binds to localhost by default and shows a "research use only, not for clinical decisions" notice.
- No patient data. The import commands warn if a file does not look like a guideline.

## 16. Open source and data policy

The platform will be open-sourced (license to decide; Apache-2.0 suggested).

- The repository contains code, prompt templates, example configs, and synthetic test data only.
- No restricted dataset is committed or redistributed. cpgQA-DE is used only for the thesis benchmarks: its importer reads files the user has downloaded under the dataset's terms, and nothing from it is copied into the repository, tests, or documentation examples.
- Guideline PDFs are not committed; users import their own. Tests use a small synthetic guideline.
- Workspaces (data, traces, results) are outside the repository or git-ignored.
- Published results can include aggregate scores; per-item outputs that reproduce dataset content stay private.

## 17. Tech stack

| Concern | Choice |
|---|---|
| Language | Python 3.11+ |
| Packaging | `uv`, `pyproject.toml` |
| CLI | Typer |
| Config and schemas | Pydantic v2, YAML |
| HTTP client | httpx (async) |
| PDF extraction | Docling |
| BM25 | `bm25s` with a German Snowball stemmer |
| Dense retrieval, rerank, NLI | `sentence-transformers` (run on Apple MPS or CUDA) |
| Storage | SQLite (stdlib `sqlite3`), zstd-compressed JSONL |
| Statistics | NumPy, SciPy |
| Web (phase 3) | FastAPI |
| Quality | pytest, ruff, mypy (core package) |

Model inference runs in external servers (llama.cpp `llama-server` by default, with the same GGUF Q4_K_M files on Mac and GPU machines). The platform does not load generation models itself.

## 18. Repository layout

```
guideline-rag-lab/
  pyproject.toml
  src/grl/
    cli/            Typer commands
    core/           concepts, IDs, hashing, config models
    corpus/         extractors, chunkers, indexes
    datasets/       importers, splits, evidence mapping
    client/         OpenAI-compatible client
    pipeline/       stages, context, prompts, answer parsing
    mitigations/    nli_filter, rerank, compression, abstention, citation
    runner/         planning, execution, caching, manifests
    evaluation/     evaluators, reports, statistics
    review/         review sets and ratings
    store/          workspace, SQLite, artifact files
    web/            FastAPI app (phase 3)
  prompts/          versioned prompt templates
  examples/         example experiments and model registries
  tests/            unit and end-to-end tests (stub endpoint, tiny corpus)
  docs/
```

## 19. Testing

- Unit tests for chunking, ID hashing, answer parsing, matrix expansion, and statistics.
- An end-to-end test runs a tiny corpus and dataset through every retriever and mitigation against a stub OpenAI-compatible endpoint started by the test suite, which returns scripted answers. It then evaluates and reports. It runs in CI and needs no real model.
- A smoke test against a real local server (`grl doctor --live`) checks the endpoint before long runs.

## 20. Milestones

| Dates | Milestone | Done when |
|---|---|---|
| 13–19 Oct | Skeleton | Workspace, corpus import with Docling extraction, `tokens` chunker, BM25 index, `index search` working on the 10 guidelines |
| 20–26 Oct | First runs | OpenAI-compatible client, model registry, cpgQA-DE importer, evidence mapping, runner with resume, MCQ scoring; pilot on the M2 with edge models |
| 27 Oct–2 Nov | Full baseline support | Dense, hybrid, oracle retrievers; reports with confidence intervals; ready for baselines on all 13 models once GPU access exists |
| 3–16 Nov | Mitigations | NLI filter, rerank, compression, abstention, citation; conversation history; LLM judge |
| 17–30 Nov | Review web app | Playground and blinded physician review queue, local only |

Experiments start as soon as the "First runs" milestone is reached, while later milestones are built.

## 21. Decisions and open questions

Decided on 11 October 2026:

- **Model support:** OpenAI-compatible endpoints only. GRL does not manage model servers, so it works the same on the Mac, a GPU machine, or a cluster (section 7).
- **PDF extraction:** Docling (section 5).
- **Judge model:** local or cloud, chosen per experiment and recorded with each score (section 11).
- **Open source:** yes, without cpgQA-DE or any other restricted data (section 16).

Open:

1. License for the open-source release.
