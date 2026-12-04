"""`stamp`, `catalog`, `inventory`, `structure` (RFC 0002 steps 1-2, RFC 0003 steps A-B).

    python -m src.modules.content_processor.cli stamp --records out/jh.records.jsonl \
        --tenant rankuno-dev
    python -m src.modules.content_processor.cli catalog --stamps out/jh.stamps.jsonl
    python -m src.modules.content_processor.cli inventory --records out/jh.records.jsonl \
        --tenant rankuno-dev

`stamp` writes `<run>.stamps.jsonl`, `<run>.chunks.jsonl` and `<run>.site.json`
next to the records (or into `--out`). Page HTML is read back from the evidence
store by its payload hash; nothing is fetched and no model is called.

`catalog` reads those three files and writes `<run>.catalog.json` and
`<run>_offering_catalog.xlsx`. With `--embed-endpoint`/`--llm-endpoint` (local or
private-network only, for example Ollama at `http://localhost:11434/v1`) it adds
checked synonym merges and card attributes; without them it is code only.

`inventory` writes `<run>.inventory.jsonl` and `<run>_seo_inventory.xlsx`: every
link, image, video and embed, the head tags, structured data with Google's required
fields checked, and the SEO/GEO issues of each page, read from the stored HTML.

`structure` writes `<run>.structured.jsonl`, one Markdown file per page in
`<run>_pages/` and `<run>_page_types.xlsx`: each page as an ordered tree (sections,
tabs, accordions, cards, tables, media) with its page type and the site profile.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path
from typing import Any

from src.core.config import get_settings
from src.integrations.evidence_store import LocalEvidenceStore
from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.export.commands import (
    iter_records,
    load_records,
    run_name_for,
)
from src.modules.content_processor.knowledge.assist import (
    AssistReport,
    LocalChat,
    LocalEmbedder,
    LocalOnlyError,
    extract_attributes,
    propose_merges,
)
from src.modules.content_processor.knowledge.catalog import build_catalog
from src.modules.content_processor.knowledge.catalog_report import write_catalog
from src.modules.content_processor.knowledge.inventory import (
    InventoryResult,
    inventory_records,
    one_per_page,
)
from src.modules.content_processor.knowledge.inventory_models import PageInventory
from src.modules.content_processor.knowledge.inventory_report import write_inventory
from src.modules.content_processor.knowledge.models import Chunk, PageStamp, SiteStamp
from src.modules.content_processor.knowledge.relabel import relabel_record
from src.modules.content_processor.knowledge.stamp import (
    PROGRESS_EVERY,
    PayloadLoader,
    Stamped,
    StampFiles,
    StampResult,
    stamp_page,
    stamp_pages,
    write_stamped,
)
from src.modules.content_processor.knowledge.structured_page import structure_records
from src.modules.content_processor.knowledge.structured_report import write_structured

__all__ = [
    "cmd_catalog",
    "cmd_inventory",
    "cmd_stamp",
    "cmd_structure",
    "inventory_file",
    "register",
    "store_loader",
    "write_stamps",
]


def store_loader(store: LocalEvidenceStore) -> PayloadLoader:
    """Read payloads from the store; a missing or unreadable one gives None."""

    def load(sha256: str) -> bytes | None:
        try:
            return store.get(sha256)
        except (OSError, ValueError):
            return None

    return load


def write_stamps(result: StampResult, out_dir: Path, run_name: str) -> dict[str, str]:
    """Write the three stamp files and return their paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "stamps": out_dir / f"{run_name}.stamps.jsonl",
        "chunks": out_dir / f"{run_name}.chunks.jsonl",
        "site": out_dir / f"{run_name}.site.json",
    }
    with paths["stamps"].open("w", encoding="utf-8") as handle:
        for stamp in result.stamps:
            handle.write(stamp.model_dump_json() + "\n")
    with paths["chunks"].open("w", encoding="utf-8") as handle:
        for chunk in result.chunks:
            handle.write(chunk.model_dump_json() + "\n")
    paths["site"].write_text(result.site.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return {k: str(v) for k, v in paths.items()}


_WORKER: dict[str, Any] = {}


def _worker_start(root: str, tenant: str, run_id: str, now: str) -> None:
    _WORKER["load"] = store_loader(LocalEvidenceStore(Path(root), tenant))
    _WORKER["run_id"] = run_id
    _WORKER["now"] = datetime.fromisoformat(now)


def _worker_stamp(line: str) -> Stamped:
    record = UrlRecord.model_validate_json(line)
    return stamp_page(record, _WORKER["load"], run_id=_WORKER["run_id"], now=_WORKER["now"])


def _stamped_in_parallel(
    path: Path, *, root: Path, tenant: str, run_id: str, now: datetime, workers: int
) -> Iterator[Stamped]:
    """Pass 1 over `workers` processes, in record order, a bounded window at a time.

    Each worker holds one page; at most `workers * 4` record lines wait in memory, so the
    pool never reads ahead through the whole file.
    """
    window = workers * 4
    context = multiprocessing.get_context("spawn")
    with (
        context.Pool(
            workers,
            initializer=_worker_start,
            initargs=(str(root), tenant, run_id, now.isoformat()),
        ) as pool,
        path.open(encoding="utf-8") as handle,
    ):
        batch: list[str] = []
        for line in handle:
            if line.strip():
                batch.append(line)
            if len(batch) >= window:
                yield from pool.imap(_worker_stamp, batch)
                batch = []
        if batch:
            yield from pool.imap(_worker_stamp, batch)


def stamp_file(
    records_path: Path,
    files: StampFiles,
    *,
    root: Path,
    tenant: str,
    workers: int = 1,
    progress: Callable[[str], None] | None = None,
) -> SiteStamp | None:
    """Stamp a run's records file, streaming (see `knowledge.stamp`); None when it is empty."""
    first = next(iter_records(records_path), None)
    if first is None:
        return None
    now = datetime.now(UTC)
    if workers > 1:
        stamped = _stamped_in_parallel(
            records_path, root=root, tenant=tenant, run_id=first.run_id, now=now, workers=workers
        )
    else:
        loader = store_loader(LocalEvidenceStore(root, tenant))
        stamped = stamp_pages(iter_records(records_path), loader, run_id=first.run_id, now=now)
    return write_stamped(
        stamped, lambda: iter_records(records_path), files, run_id=first.run_id, progress=progress
    )


def _worker_relabel(line: str) -> tuple[str, int]:
    record, changed = relabel_record(UrlRecord.model_validate_json(line), _WORKER["load"])
    return (record.model_dump_json() if changed else line.rstrip("\n")), changed


def cmd_relabel(args: argparse.Namespace) -> int:
    """Write a copy of a run's records with the places of the texts decided again."""
    source, target = Path(args.records), Path(args.out)
    if source.resolve() == target.resolve():
        sys.stderr.write("--out must be another file: the saved records are never overwritten\n")
        return 2
    root = Path(args.evidence_root) if args.evidence_root else get_settings().cp_evidence_root
    workers = args.workers or get_settings().cp_stamp_workers
    target.parent.mkdir(parents=True, exist_ok=True)
    pages = changed_pages = 0
    start = (str(root), args.tenant, "relabel", datetime.now(UTC).isoformat())
    with (
        multiprocessing.get_context("spawn").Pool(workers, _worker_start, start) as pool,
        source.open(encoding="utf-8") as handle,
        target.open("w", encoding="utf-8", newline="\n") as out,
    ):
        while batch := [line for line in islice(handle, workers * 4) if line.strip()]:
            for text, changed in pool.imap(_worker_relabel, batch):
                out.write(text + "\n")
                pages += 1
                changed_pages += bool(changed)
                if pages % PROGRESS_EVERY == 0:
                    sys.stderr.write(f"{pages} pages read, {changed_pages} corrected\n")
                    sys.stderr.flush()
    sys.stdout.write(json.dumps({"pages": pages, "corrected": changed_pages}) + "\n")
    return 0


def cmd_stamp(args: argparse.Namespace) -> int:
    """Stamp a run's records and write stamps, chunks and site facts (streaming)."""
    records_path = Path(args.records)
    root = Path(args.evidence_root) if args.evidence_root else get_settings().cp_evidence_root
    run_name = args.run_name or run_name_for(records_path)
    out_dir = Path(args.out) if args.out else records_path.parent
    files = StampFiles.beside(out_dir, run_name)
    workers = args.workers or get_settings().cp_stamp_workers
    started = time.monotonic()

    def progress(note: str) -> None:
        sys.stderr.write(f"{note} ({time.monotonic() - started:.0f} s)\n")
        sys.stderr.flush()

    site = stamp_file(
        records_path, files, root=root, tenant=args.tenant, workers=workers, progress=progress
    )
    if site is None:
        sys.stderr.write(f"{records_path}: no records\n")
        return 2
    count = total = 0
    smallest = largest = None
    with files.chunks.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            tokens = Chunk.model_validate_json(line).token_estimate
            count += 1
            total += tokens
            smallest = tokens if smallest is None else min(smallest, tokens)
            largest = tokens if largest is None else max(largest, tokens)
    summary: dict[str, Any] = {
        "run_id": site.run_id,
        "site": site.site,
        "site_name": site.site_name,
        "pages": site.pages,
        "knowledge_pages": site.knowledge_pages,
        "excluded": site.excluded,
        "chunks": count,
        "chunk_tokens": {
            "min": smallest or 0,
            "max": largest or 0,
            "mean": round(total / count, 1) if count else 0,
        },
        "menus": len(site.menus),
        "metadata_coverage": site.metadata_coverage,
        "workers": workers,
        "seconds": round(time.monotonic() - started, 1),
        "files": {
            "stamps": str(files.stamps),
            "chunks": str(files.chunks),
            "site": str(files.site),
        },
    }
    sys.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return 0


def _stamps_base(path: Path) -> tuple[Path, str]:
    name = path.name
    run = name[: -len(".stamps.jsonl")] if name.endswith(".stamps.jsonl") else path.stem
    return path.parent, run


def cmd_catalog(args: argparse.Namespace) -> int:
    """Build the offering catalog from a run's stamps, chunks and site file."""
    folder, run_name = _stamps_base(Path(args.stamps))
    run_name = args.run_name or run_name
    site_path = folder / f"{run_name}.site.json"
    chunks_path = folder / f"{run_name}.chunks.jsonl"
    for needed in (Path(args.stamps), site_path, chunks_path):
        if not needed.exists():
            sys.stderr.write(f"{needed}: not found (run `stamp` first)\n")
            return 2
    for endpoint, model, flag in (
        (args.embed_endpoint, args.embed_model, "--embed-endpoint"),
        (args.llm_endpoint, args.llm_model, "--llm-endpoint"),
    ):
        if endpoint and not model:
            sys.stderr.write(f"{flag} needs its model (--embed-model / --llm-model)\n")
            return 2
    site = SiteStamp.model_validate_json(site_path.read_text(encoding="utf-8"))
    with Path(args.stamps).open(encoding="utf-8") as handle:
        stamps = [PageStamp.model_validate_json(line) for line in handle if line.strip()]
    with chunks_path.open(encoding="utf-8") as handle:
        chunks = [Chunk.model_validate_json(line) for line in handle if line.strip()]
    catalog = build_catalog(site, stamps, chunks)
    report = AssistReport()
    try:
        if args.embed_endpoint:
            embedder = LocalEmbedder(args.embed_endpoint, args.embed_model)
            try:
                propose_merges(catalog, embedder, report)
            finally:
                embedder.close()
        if args.llm_endpoint:
            chat = LocalChat(args.llm_endpoint, args.llm_model)
            try:
                extract_attributes(catalog, {c.chunk_id: c for c in chunks}, chat, report)
            finally:
                chat.close()
    except LocalOnlyError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    catalog.stats.update({f"assist_{k}": v for k, v in vars(report).items() if v})
    files = write_catalog(catalog, Path(args.out) if args.out else folder, run_name)
    summary = {
        "run_id": catalog.run_id,
        "site_name": catalog.site_name,
        "stats": catalog.stats,
        "engines": catalog.engines,
        "files": files,
    }
    sys.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return 0


def _worker_inventory_start(root: str, tenant: str, now: str) -> None:
    _WORKER["load"] = store_loader(LocalEvidenceStore(Path(root), tenant))
    _WORKER["now"] = datetime.fromisoformat(now)


def _worker_inventory(line: str) -> PageInventory:
    record = UrlRecord.model_validate_json(line)
    return inventory_records([record], _WORKER["load"], now=_WORKER["now"]).pages[0]


def _inventoried_in_parallel(
    path: Path, *, root: Path, tenant: str, now: datetime, workers: int
) -> Iterator[PageInventory]:
    """Inventory `path` over `workers` processes, in record order, a bounded window at a time."""
    window = workers * 4
    context = multiprocessing.get_context("spawn")
    with (
        context.Pool(
            workers,
            initializer=_worker_inventory_start,
            initargs=(str(root), tenant, now.isoformat()),
        ) as pool,
        path.open(encoding="utf-8") as handle,
    ):
        batch: list[str] = []
        for line in handle:
            if line.strip():
                batch.append(line)
            if len(batch) >= window:
                yield from pool.imap(_worker_inventory, batch)
                batch = []
        if batch:
            yield from pool.imap(_worker_inventory, batch)


def inventory_file(
    records_path: Path,
    *,
    root: Path,
    tenant: str,
    workers: int = 1,
) -> InventoryResult | None:
    """Inventory a run's records file, streaming (one record in memory at a time); None if empty."""
    first = next(iter_records(records_path), None)
    if first is None:
        return None
    now = datetime.now(UTC)
    if workers > 1:
        pages = list(
            _inventoried_in_parallel(
                records_path, root=root, tenant=tenant, now=now, workers=workers
            )
        )
    else:
        loader = store_loader(LocalEvidenceStore(root, tenant))
        pages = [
            inventory_records([record], loader, now=now).pages[0]
            for record in iter_records(records_path)
        ]
    from src.modules.content_processor.knowledge.inventory import _summary

    pages = one_per_page(pages)
    return InventoryResult(pages, _summary(pages))


def cmd_inventory(args: argparse.Namespace) -> int:
    """Inventory a run's pages for SEO and GEO and write the JSON lines and workbook."""
    records_path = Path(args.records)
    root = Path(args.evidence_root) if args.evidence_root else get_settings().cp_evidence_root
    workers = args.workers if args.workers is not None else get_settings().cp_stamp_workers
    result = inventory_file(records_path, root=root, tenant=args.tenant, workers=max(1, workers))
    if result is None:
        sys.stderr.write(f"{records_path}: no records\n")
        return 2
    run_name = args.run_name or run_name_for(records_path)
    out_dir = Path(args.out) if args.out else records_path.parent
    files = write_inventory(result.pages, out_dir, run_name)
    sys.stdout.write(json.dumps({**result.summary, "files": files}, indent=2) + "\n")
    return 0


def cmd_structure(args: argparse.Namespace) -> int:
    """Build each page's tree, Markdown and page type; write them with the site profile."""
    records_path = Path(args.records)
    records = load_records(records_path)
    if not records:
        sys.stderr.write(f"{records_path}: no records\n")
        return 2
    root = Path(args.evidence_root) if args.evidence_root else get_settings().cp_evidence_root
    result = structure_records(records, store_loader(LocalEvidenceStore(root, args.tenant)))
    run_name = args.run_name or run_name_for(records_path)
    out_dir = Path(args.out) if args.out else records_path.parent
    files = write_structured(result.pages, result.summary, out_dir, run_name)
    sys.stdout.write(json.dumps({**result.summary, "files": files}, indent=2) + "\n")
    return 0


def _add_exit_with_parent(parser: Any) -> None:
    """The flag the app passes to every step of a scrape; the CLI's `main` acts on it."""
    parser.add_argument(
        "--exit-with-parent",
        action="store_true",
        help="stop when the program that started this one is gone",
    )


def register(subparsers: Any) -> None:
    """Add the `stamp`, `catalog` and `inventory` subcommands to the CLI's subparsers."""
    parser = subparsers.add_parser("stamp", help="stamp pages and build context-preserving chunks")
    parser.add_argument("--records", required=True, help="UrlRecord JSONL file")
    parser.add_argument("--tenant", required=True, help="evidence tenant, e.g. rankuno-dev")
    parser.add_argument(
        "--evidence-root", default=None, help="evidence store root (default: CP_EVIDENCE_ROOT)"
    )
    parser.add_argument("--out", default=None, help="output directory (default: next to records)")
    parser.add_argument(
        "--run-name",
        default=None,
        help="prefix of the output files (default: the records file name, x.records.jsonl -> x)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help="processes parsing pages in parallel (default: CP_STAMP_WORKERS)",
    )
    _add_exit_with_parent(parser)
    parser.set_defaults(func=cmd_stamp)

    again = subparsers.add_parser(
        "relabel", help="correct where the texts of saved pages sit (menu, main content, ...)"
    )
    again.add_argument("--records", required=True, help="UrlRecord JSONL file (kept as it is)")
    again.add_argument("--out", required=True, help="the corrected copy to write")
    again.add_argument("--tenant", required=True, help="evidence tenant, e.g. rankuno-dev")
    again.add_argument(
        "--evidence-root", default=None, help="evidence store root (default: CP_EVIDENCE_ROOT)"
    )
    again.add_argument("--workers", type=int, default=0, help="processes reading pages in parallel")
    _add_exit_with_parent(again)
    again.set_defaults(func=cmd_relabel)

    cat = subparsers.add_parser("catalog", help="build the site's offering catalog from stamps")
    cat.add_argument("--stamps", required=True, help="<run>.stamps.jsonl written by `stamp`")
    cat.add_argument("--out", default=None, help="output directory (default: next to stamps)")
    cat.add_argument("--run-name", default=None, help="prefix of the input and output files")
    cat.add_argument("--embed-endpoint", default=None, help="local embeddings URL (optional)")
    cat.add_argument("--embed-model", default=None, help="embedding model, e.g. bge-m3")
    cat.add_argument("--llm-endpoint", default=None, help="local chat URL (optional)")
    cat.add_argument("--llm-model", default=None, help="instruct model, e.g. qwen2.5:14b")
    _add_exit_with_parent(cat)
    cat.set_defaults(func=cmd_catalog)

    inv = subparsers.add_parser(
        "inventory", help="list every link, image, embed, tag and SEO/GEO issue of each page"
    )
    inv.add_argument("--records", required=True, help="UrlRecord JSONL file")
    inv.add_argument("--tenant", required=True, help="evidence tenant, e.g. rankuno-dev")
    inv.add_argument(
        "--evidence-root", default=None, help="evidence store root (default: CP_EVIDENCE_ROOT)"
    )
    inv.add_argument("--out", default=None, help="output directory (default: next to records)")
    inv.add_argument("--run-name", default=None, help="prefix of the output files")
    inv.add_argument(
        "--workers",
        type=int,
        default=None,
        help="worker processes for page inventory (default: CP_STAMP_WORKERS)",
    )
    _add_exit_with_parent(inv)
    inv.set_defaults(func=cmd_inventory)

    st = subparsers.add_parser(
        "structure", help="each page as an ordered tree and Markdown, with its page type"
    )
    st.add_argument("--records", required=True, help="UrlRecord JSONL file")
    st.add_argument("--tenant", required=True, help="evidence tenant, e.g. rankuno-dev")
    st.add_argument(
        "--evidence-root", default=None, help="evidence store root (default: CP_EVIDENCE_ROOT)"
    )
    st.add_argument("--out", default=None, help="output directory (default: next to records)")
    st.add_argument("--run-name", default=None, help="prefix of the output files")
    st.set_defaults(func=cmd_structure)
