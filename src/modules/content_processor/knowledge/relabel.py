"""Label the parts of already saved pages again, from their saved HTML.

The place of every text on the page (`ui_region`: main content, menu, footer, ...) is decided
when the page is captured. When a rule is corrected later, this writes a copy of the run's
records with the corrected places. Texts, ids and evidence stay as they are; nothing is
fetched. Build the knowledge base from the new file afterwards.
"""

from __future__ import annotations

from collections import defaultdict, deque

from src.modules.content_processor.adapters.html_source import extract_html_source
from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.enums import UiRegion
from src.modules.content_processor.knowledge.stamp import PayloadLoader

__all__ = ["relabel_record"]


def relabel_record(record: UrlRecord, load_payload: PayloadLoader) -> tuple[UrlRecord, int]:
    """The record with the places of its HTML texts decided again, and how many changed."""
    url = str(record.final_url or record.requested_url)
    regions: dict[str, dict[str, deque[UiRegion]]] = {}
    blocks, changed = [], 0
    for block in record.blocks:
        new = block.ui_region
        if block.method == "html_source" and block.evidence_ids:
            sha = block.evidence_ids[0].removeprefix("evidence:")
            if sha not in regions:
                # the same text can sit in a menu and in the article: matched in page order
                found: dict[str, deque[UiRegion]] = defaultdict(deque)
                body = load_payload(sha)
                if body is not None:
                    page = extract_html_source(
                        body, base_url=url, evidence_id="relabel", resource_id="relabel"
                    )
                    for b in page.blocks:
                        if b.ui_region is not None:
                            found[b.normalized_text].append(b.ui_region)
                regions[sha] = found
            left = regions[sha].get(block.normalized_text)
            if left:
                new = left.popleft()
        if new is not block.ui_region:
            block = block.model_copy(update={"ui_region": new})
            changed += 1
        blocks.append(block)
    if not changed:
        return record, 0
    return record.model_copy(update={"blocks": blocks}), changed
