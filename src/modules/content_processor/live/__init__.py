"""Read one page of a website in real time, without scraping the website.

The live lane is for pages the engine needs now (a competitor's ranking page for the
keyword of a card) when that website has no scrape: a single polite download through
the same address rules as the scraper (public hosts only, robots.txt respected), with
a size and time cap, a per-run page cap and a cache so a page is read once a few days.
"""

from src.modules.content_processor.live.reader import (
    LivePage,
    LiveReader,
    LiveRefusal,
    live_reader,
)

__all__ = ["LivePage", "LiveReader", "LiveRefusal", "live_reader"]
