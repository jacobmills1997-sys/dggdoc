"""
dggdoc -- Digital Ground Game document generation library.

On-brand documents (PDF reports, memos, briefs, pitches, one-pagers, Google
Slides / PowerPoint decks, MediaWiki pages) generated in pure Python from the
digitalgroundgame.org brand. See STYLEGUIDE.md for the spec.

Quick use:
    from dggdoc import blocks_from_file, build_doc
    meta, blocks = blocks_from_file("plan.md")
    build_doc(meta, blocks, "report", "out/plan.pdf")

Custom documents:
    from dggdoc import DGGDoc, BRAND, RED, INK
    class MyDoc(DGGDoc): ...

Everything funnels through the block IR (see DGGDoc.render_blocks):
    ("h1"|"h2"|"h3", text) ("p", text) ("ul"|"ol", [items])
    ("callout", text) ("note", text) ("table", {"header": [...], "rows": [[...]]})
"""
from .brand import (
    DGGDoc, ensure_package, check_fonts, lh_for, safe_name,
    BRAND, DARK, RED, INK, PAPER, PERI, MUTED, WHITE, DGG_URL,
)
from .render import build_doc, TEMPLATES
from .templates import Report, Memo, Pitch, OnePager


def blocks_from_file(path):
    """Parse .md/.tex/.docx/.odt/.html/.wiki/groff into (meta, blocks)."""
    from .ingest import blocks_from_file as _bff
    return _bff(path)


__version__ = "0.1.0"
__all__ = [
    "DGGDoc", "Report", "Memo", "Pitch", "OnePager",
    "blocks_from_file", "build_doc", "TEMPLATES",
    "ensure_package", "check_fonts", "lh_for", "safe_name",
    "BRAND", "DARK", "RED", "INK", "PAPER", "PERI", "MUTED", "WHITE",
    "DGG_URL", "__version__",
]
