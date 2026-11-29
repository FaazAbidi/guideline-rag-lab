# Contributing to Guideline RAG Lab

Thank you for helping. Bug reports, questions, documentation fixes and code are all welcome.

## Before you start

- **Found a bug or have an idea?** Open an [issue](https://github.com/FaazAbidi/guideline-rag-lab/issues) first, so we can agree on the approach before you spend time on code.
- **Small fixes** (typos, documentation, obvious bugs) can go straight to a pull request.
- **Security problems** should not be reported in public issues; see [SECURITY.md](SECURITY.md).

## Development setup

You need Python 3.11–3.13, [uv](https://docs.astral.sh/uv/) and, for the dashboard, Node.js 22.

```sh
git clone https://github.com/FaazAbidi/guideline-rag-lab.git
cd guideline-rag-lab
uv sync
npm --prefix web ci
```

## Running the checks

These are the same checks that CI runs on every pull request:

```sh
uv run ruff format --check .
uv run ruff check .
uv run pytest -q
```

```sh
npm --prefix web run format:check
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web test
```

`uv run pytest -q --run-slow` also runs the tests that load Docling and the real reranker and NLI models. They are slower and download models on the first run.

`uv run ruff format .` and `npm --prefix web run format` fix formatting automatically.

## Making a change

1. Create a branch from `main`.
2. Keep the change focused on one thing; unrelated clean-ups belong in a separate pull request.
3. Add or update tests for the behaviour you change.
4. Update the README or `docs/design.md` if commands, options or behaviour change.
5. Open a pull request that explains what changed and why, and how you tested it.

## Guidelines for the code

- Commands never prompt; all input comes from arguments, options or environment variables, and every command supports `--json`.
- Results must stay reproducible: anything that changes an answer (prompts, index settings, decoding) is part of the stored configuration and its hash.
- Prompt templates are versioned. Change a prompt by adding a new version, not by editing an existing one, so that earlier runs stay comparable.
- Do not commit guideline PDFs, benchmark data, model files, workspaces or API keys.

## Code of conduct

Be respectful and constructive. Harassment or personal attacks are not tolerated; maintainers may remove comments or contributors that break this rule.
