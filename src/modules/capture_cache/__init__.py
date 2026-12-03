"""Shared cross-project domain capture cache and business-line slicing."""

from src.modules.capture_cache.store import (
    CaptureCache,
    CaptureEntry,
    cache_for,
    domain_key,
    slice_keywords_for_project,
)

__all__ = [
    "CaptureCache",
    "CaptureEntry",
    "cache_for",
    "domain_key",
    "slice_keywords_for_project",
]
