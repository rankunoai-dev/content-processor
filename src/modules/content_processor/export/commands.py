"""`report` subcommand for the CLI (WORK_BREAKDOWN §4.2: L6 wires `register`).

    python -m src.modules.content_processor.cli report --records run.records.jsonl --out reports/

`--records` is a JSONL file with one `UrlRecord` per line (as written by the
dry run once L6 wires `url_records_for_run` into it).

R4 runs deterministic contradiction checks by default. `--nli-endpoint` (a
local OpenAI-compatible URL such as `http://localhost:11434/v1`) with
`--nli-model` adds the NLI judge; non-local endpoints are refused while the
cost ceiling is $0. `--decisions` carries reviewer decisions forward from an
earlier R4 CSV or JSONL.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Iterator, Sequence
from pathlib import Path
from typing import Any

from src.modules.content_processor.analysis.contradictions import (
    ContradictionConfig,
    load_reviewer_decisions,
)
from src.modules.content_processor.analysis.nli import GatewayJudge, JudgeRefusedError
from src.modules.content_processor.analysis.overlap import OverlapConfig
from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.export.bundle import write_run_reports
from src.modules.content_processor.export.decisions import (
    contradiction_decisions,
    decisions_path,
    merge_carried,
    read_decisions,
    review_decisions,
)

__all__ = [
    "RecordFiles",
    "cmd_report",
    "iter_records",
    "load_records",
    "register",
    "run_name_for",
]


def run_name_for(records_path: Path) -> str:
    """The run's name from its records file: `exports/jh2.records.jsonl` -> `jh2`."""
    name = records_path.name
    for suffix in (".records.jsonl", ".jsonl"):
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)]
    return records_path.stem


def load_records(path: Path) -> list[UrlRecord]:
    """Read and validate UrlRecords from JSONL; blank lines are ignored.

    Everything is held in memory (about 6 KB per text block: a 7,000-page site is over
    5 GB). Anything that loops over a whole run once should use `iter_records` instead.
    """
    return list(iter_records(path))


def iter_records(path: Path) -> Iterator[UrlRecord]:
    """The UrlRecords of a JSONL file one at a time: one record in memory, whatever its size.

    Lines are split on line feeds only (file iteration), never on U+2028 inside page text.
    """
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = UrlRecord.model_validate_json(line)
            except ValueError as exc:
                msg = f"{path}:{number}: not a UrlRecord: {exc}"
                raise ValueError(msg) from exc
            yield record


class RecordFiles:
    """Records of one or more JSONL files, read from disk each time they are looped over.

    A report never needs every record at once: each one turns the records into its own
    small form (facts, fingerprints, paragraphs, statements, rows) in one pass. A list of
    records costs about 6 KB per text block, over 5 GB for a 7,000-page site, which no
    1-4 GB container has; looping over this holds one record. Each loop reads the files
    again (time, not memory). URLs in a file's `excluded` set are left out.
    """

    def __init__(self, files: Sequence[tuple[Path, Collection[str]]]) -> None:
        """`files`: each records file with the URLs to leave out of it."""
        self._files = list(files)
        self._count: int | None = None

    @classmethod
    def of(cls, path: Path) -> RecordFiles:
        """All records of one file."""
        return cls([(path, ())])

    def __iter__(self) -> Iterator[UrlRecord]:
        """Read the files again, one record at a time."""
        count = 0
        for path, excluded in self._files:
            for record in iter_records(path):
                if record.requested_url in excluded:
                    continue  # a reviewer excluded it from the reports
                count += 1
                yield record
        self._count = count  # reached only when a loop ran to the end

    def __len__(self) -> int:
        """How many records a loop gives (counted by one loop when none ran yet)."""
        if self._count is None:
            self._count = sum(1 for _ in self)
        return self._count


def cmd_report(args: argparse.Namespace) -> int:
    """Write the Lane 5 report bundle for a run's records."""
    records = RecordFiles.of(Path(args.records))  # streamed: one record in memory
    config = OverlapConfig(
        shingle_size=args.shingle_size,
        threshold=args.threshold / 100.0,
        metric=args.metric,
        strict=args.strict,
        include_boilerplate=args.overlap_boilerplate,
    )
    judge: GatewayJudge | None = None
    if args.nli_endpoint:
        if not args.nli_model:
            sys.stderr.write("--nli-endpoint needs --nli-model\n")
            return 2
        try:
            judge = GatewayJudge(args.nli_endpoint, args.nli_model)
        except JudgeRefusedError as exc:
            sys.stderr.write(f"{exc}\n")
            return 2
    records_path = Path(args.records)
    run_name = args.run_name or run_name_for(records_path)
    # Decisions saved in the web app for this run, then any earlier R4 given by hand.
    saved = read_decisions(decisions_path(records_path.parent, run_name))
    earlier = load_reviewer_decisions(Path(args.decisions)) if args.decisions else None
    decisions = merge_carried(contradiction_decisions(saved), earlier)
    try:
        manifest: dict[str, Any] = write_run_reports(
            records,
            Path(args.out),
            run_id=args.run,
            run_name=run_name,
            overlap=config,
            contradictions=ContradictionConfig(threshold=args.contradiction_threshold / 100.0),
            judge=judge,
            decisions=decisions,
            review_decisions=review_decisions(saved),
        )
    finally:
        if judge is not None:
            judge.close()
    sys.stdout.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return 0


def register(subparsers: Any) -> None:
    """Add the `report` subcommand to the CLI's subparsers."""
    parser = subparsers.add_parser("report", help="write R1, review queue, R2, R4 and the explorer")
    parser.add_argument("--records", required=True, help="UrlRecord JSONL file")
    parser.add_argument("--out", required=True, help="output directory")
    parser.add_argument("--run", default=None, help="run id (defaults to the records' run id)")
    parser.add_argument(
        "--run-name",
        default=None,
        help="prefix of every report file (default: the records file name, x.records.jsonl -> x)",
    )
    parser.add_argument("--threshold", type=float, default=80.0, help="overlap %% (default 80)")
    parser.add_argument("--metric", choices=["jaccard", "containment"], default="jaccard")
    parser.add_argument("--shingle-size", type=int, default=5)
    parser.add_argument("--strict", action="store_true", help="every pair in a group must pass")
    parser.add_argument(
        "--overlap-boilerplate",
        action="store_true",
        help="include nav/chrome/footer text in the overlap analysis",
    )
    parser.add_argument(
        "--contradiction-threshold",
        type=float,
        default=70.0,
        help="judge contradiction %% at which R4 reports a pair (default 70)",
    )
    parser.add_argument("--nli-endpoint", default=None, help="local OpenAI-compatible URL")
    parser.add_argument("--nli-model", default=None, help="model name at the endpoint")
    parser.add_argument("--decisions", default=None, help="earlier R4 CSV/JSONL to carry forward")
    parser.add_argument(
        "--exit-with-parent",
        action="store_true",
        help="stop when the program that started this one is gone",
    )
    parser.set_defaults(func=cmd_report)
