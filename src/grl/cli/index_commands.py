from collections import Counter
from typing import Annotated

import typer
from rich.console import Console

from grl.chunking import TokenChunkerConfig
from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import DryRunOption, JsonOption, WorkspaceOption
from grl.cli.output import Output, table
from grl.errors import NotFoundError
from grl.indexes import IndexSpec, IndexStore
from grl.retrieval.bm25 import Bm25Config

app = typer.Typer(help="Build and query retrieval indexes.", no_args_is_help=True)

IndexArgument = Annotated[str, typer.Argument(help="Index id or a unique prefix of it.")]


@app.command(
    "build",
    help="Chunk a corpus and build a BM25 index. Rebuilding the same settings reuses the index.",
    epilog="Example: grl index build --corpus thesis --size 500 --overlap 50",
)
@handle_errors
def build(
    corpus: Annotated[str, typer.Option(help="Corpus to index.")],
    size: Annotated[int, typer.Option(help="Chunk size in tokens.")] = 500,
    overlap: Annotated[int, typer.Option(help="Tokens shared by consecutive chunks.")] = 50,
    tokenizer: Annotated[
        str, typer.Option(help="Tokenizer for chunk sizes: cl100k_base, o200k_base or words.")
    ] = "cl100k_base",
    k1: Annotated[float, typer.Option(help="BM25 term saturation.")] = 1.5,
    b: Annotated[float, typer.Option(help="BM25 length normalisation.")] = 0.75,
    stemming: Annotated[bool, typer.Option(help="Apply German Snowball stemming.")] = True,
    stopwords: Annotated[bool, typer.Option(help="Remove German stop words.")] = True,
    workspace: WorkspaceOption = None,
    dry_run: DryRunOption = False,
    json_output: JsonOption = False,
) -> None:
    spec = IndexSpec(
        corpus=corpus,
        chunker=TokenChunkerConfig(size=size, overlap=overlap, tokenizer=tokenizer),
        retriever=Bm25Config(k1=k1, b=b, stemming=stemming, stopwords=stopwords),
    )
    store = IndexStore(services.open_workspace(workspace))
    output = Output(json_output)
    if dry_run:
        plan = store.plan(spec)
        data = {"status": "planned", "index_id": plan.index_id, "exists": plan.exists, "spec": spec}
        output.emit(
            data,
            lambda console: console.print(
                f"Index {plan.index_id} {'already exists' if plan.exists else 'would be built'}"
            ),
        )
        return
    result = store.build(spec)

    def render(console: Console) -> None:
        index = result.index
        console.print(
            f"Index {index.id} {result.status}: {index.chunk_count} chunks "
            f"from {len(index.guideline_keys)} guidelines"
        )

    output.emit(result.model_dump(), render)


@app.command("list", help="List built indexes.", epilog="Example: grl index list --json")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    indexes = IndexStore(services.open_workspace(workspace)).all()

    def render(console: Console) -> None:
        rows = [
            [i.id, i.spec.corpus, i.spec.chunker.size, i.spec.chunker.overlap, i.chunk_count]
            for i in indexes
        ]
        console.print(table("Index", "Corpus", "Size", "Overlap", "Chunks", rows=rows))

    Output(json_output).emit({"indexes": indexes}, render)


@app.command(
    "inspect",
    help="Show an index's settings and chunk counts per guideline.",
    epilog="Example: grl index inspect 3f2a",
)
@handle_errors
def inspect(
    index: IndexArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    store = IndexStore(services.open_workspace(workspace))
    record = store.get(index)
    per_guideline = Counter(chunk.guideline_key for chunk in store.chunks(record.id))

    def render(console: Console) -> None:
        console.print_json(record.spec.model_dump_json())
        rows = [[key, count] for key, count in sorted(per_guideline.items())]
        console.print(table("Guideline", "Chunks", rows=rows))

    Output(json_output).emit({"index": record, "chunks_per_guideline": per_guideline}, render)


@app.command(
    "search",
    help="Search an index and print the ranked chunks.",
    epilog='Example: grl index search 3f2a "Dauer der adjuvanten Chemotherapie" --top-k 5',
)
@handle_errors
def search(
    index: IndexArgument,
    query: Annotated[str, typer.Argument(help="Search query.")],
    top_k: Annotated[int, typer.Option(min=1, help="Number of chunks to return.")] = 5,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    results = IndexStore(services.open_workspace(workspace)).search(index, query, top_k)
    data = [{"rank": r.hit.rank, "score": r.hit.score, "chunk": r.chunk} for r in results]

    def render(console: Console) -> None:
        rows = [
            [
                r.hit.rank,
                f"{r.hit.score:.2f}",
                r.chunk.guideline_key,
                f"{r.chunk.page_start}–{r.chunk.page_end}",
                " ".join(r.chunk.text.split())[:120],
            ]
            for r in results
        ]
        console.print(table("#", "Score", "Guideline", "Pages", "Text", rows=rows))

    Output(json_output).emit({"query": query, "results": data}, render)


@app.command(
    "chunk",
    help="Print one chunk of an index in full.",
    epilog="Example: grl index chunk 3f2a 9c1d0e7a52b4f6aa",
)
@handle_errors
def chunk(
    index: IndexArgument,
    chunk_id: Annotated[str, typer.Argument(help="Chunk id.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    store = IndexStore(services.open_workspace(workspace))
    found = next((c for c in store.chunks(index) if c.id == chunk_id), None)
    if found is None:
        raise NotFoundError(f"Chunk '{chunk_id}' is not in index {index}")

    def render(console: Console) -> None:
        console.print(
            f"[bold]{found.guideline_key}[/] pages {found.page_start}–{found.page_end}"
            f" · {found.section or 'no section'}"
        )
        console.print(found.text, markup=False, highlight=False)

    Output(json_output).emit({"chunk": found}, render)
