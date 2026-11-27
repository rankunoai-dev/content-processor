"""A contradiction judge that runs on this computer: a small NLI cross-encoder (ONNX).

`analysis.nli` judges through a chat model on a model server (Ollama), which is often
not running. This judge needs no server: `cross-encoder/nli-deberta-v3-xsmall`
(Apache-2.0, 87 MB in its 8-bit CPU form) reads a premise and a hypothesis and gives
three probabilities: contradiction, entailment, neutral. It is downloaded once into
`CP_MODEL_CACHE_DIR` (public model files; no page text leaves the machine) and runs
with onnxruntime on the CPU.

It is English-only: on other languages its scores are unreliable, and the audit says
so. Any failure (no download, a broken file) gives `None` with the reason, never an
exception, so the audit still runs on its deterministic checks.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["DEFAULT_NLI_MODEL", "LocalNli", "NliScores", "open_local_nli"]

DEFAULT_NLI_MODEL = "cross-encoder/nli-deberta-v3-xsmall"
_ONNX_FILE = "onnx/model_quint8_avx2.onnx"
_MAX_TOKENS = 256


@dataclass(frozen=True)
class NliScores:
    """How likely the hypothesis contradicts, follows from or is unrelated to the premise."""

    contradiction: float
    entailment: float
    neutral: float


class LocalNli:
    """Scores sentence pairs with the ONNX cross-encoder."""

    def __init__(self, session: Any, tokenizer: Any, labels: dict[int, str], model: str) -> None:
        """Bind to a loaded session and tokenizer (use `open_local_nli`)."""
        self._session = session
        self._tokenizer = tokenizer
        self._labels = labels
        self._inputs = {i.name for i in session.get_inputs()}
        self.model = model

    def score(self, pairs: Sequence[tuple[str, str]], batch: int = 16) -> list[NliScores]:
        """Scores of (premise, hypothesis) pairs, in order."""
        import numpy as np

        out: list[NliScores] = []
        for start in range(0, len(pairs), batch):
            chunk = pairs[start : start + batch]
            encoded = self._tokenizer.encode_batch([(a, b) for a, b in chunk])
            width = max(len(e.ids) for e in encoded)
            ids = np.zeros((len(encoded), width), dtype=np.int64)
            mask = np.zeros((len(encoded), width), dtype=np.int64)
            types = np.zeros((len(encoded), width), dtype=np.int64)
            for row, e in enumerate(encoded):
                ids[row, : len(e.ids)] = e.ids
                mask[row, : len(e.ids)] = e.attention_mask
                types[row, : len(e.ids)] = e.type_ids
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": types}
            logits = self._session.run(None, {k: v for k, v in feed.items() if k in self._inputs})[
                0
            ]
            for row in logits:
                top = max(float(x) for x in row)
                exps = [math.exp(float(x) - top) for x in row]
                total = sum(exps)
                probs = {self._labels[i]: exps[i] / total for i in range(len(exps))}
                out.append(
                    NliScores(
                        contradiction=probs.get("contradiction", 0.0),
                        entailment=probs.get("entailment", 0.0),
                        neutral=probs.get("neutral", 0.0),
                    )
                )
        return out

    def both_ways(self, pairs: Sequence[tuple[str, str]], batch: int = 16) -> list[NliScores]:
        """Each pair judged both ways round; the higher contradiction and entailment kept."""
        forward = self.score(pairs, batch)
        backward = self.score([(b, a) for a, b in pairs], batch)
        return [
            NliScores(
                contradiction=max(f.contradiction, r.contradiction),
                entailment=max(f.entailment, r.entailment),
                neutral=min(f.neutral, r.neutral),
            )
            for f, r in zip(forward, backward, strict=True)
        ]


def open_local_nli(
    cache_dir: Path, model: str = DEFAULT_NLI_MODEL, *, threads: int = 2
) -> tuple[LocalNli | None, str]:
    """The judge, or None with the reason (downloads the model files on first use)."""
    try:
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer
    except ImportError as exc:  # pragma: no cover - all three come with fastembed
        return None, f"the local contradiction model needs {exc.name}"
    try:
        files = {
            name: hf_hub_download(model, name, cache_dir=str(cache_dir))
            for name in (_ONNX_FILE, "tokenizer.json", "config.json")
        }
        config = json.loads(Path(files["config.json"]).read_text(encoding="utf-8"))
        labels = {int(k): str(v).lower() for k, v in config["id2label"].items()}
        tokenizer = Tokenizer.from_file(files["tokenizer.json"])
        tokenizer.enable_truncation(_MAX_TOKENS)
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        session = ort.InferenceSession(
            files[_ONNX_FILE], options, providers=["CPUExecutionProvider"]
        )
    except Exception as exc:  # noqa: BLE001 - offline, broken download: the audit still runs
        return None, f"the local contradiction model could not be loaded: {str(exc)[:200]}"
    if {"contradiction", "entailment"} - set(labels.values()):
        return None, f"{model} does not label contradiction and entailment"
    return LocalNli(session, tokenizer, labels, model), ""
