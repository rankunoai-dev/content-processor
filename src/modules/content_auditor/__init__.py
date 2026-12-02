"""Content Auditor: audit pages against a brand guide or the RankUno content rulebook.

An analyst picks a profile (the default rulebook, a bundled client layer, or one imported
from a brand guide they upload), then the pages: every stored page of a previously scraped
project, a list of its addresses, or a list of addresses looked up in every project. Pages
are audited from their stored copies with the COIE engine (`coie/`, vendored from the
content-auditor project): headings, keywords, meta, FAQs, missing sections, statistics,
references and the guide's own checks, rule-based only. Addresses with no stored copy are
listed, and can be added to their website and scraped. Results show side by side per
website and download as Excel, CSV, Word, PDF or JSON.
"""
