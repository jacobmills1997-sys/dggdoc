#!/usr/bin/env python3
"""
Digital Ground Game -- source ingestion: any supported format -> block IR.

Every parser returns (meta, blocks) where meta is a dict (title/author/date
when the source declares them) and blocks is the shared IR rendered by
DGGDoc.render_blocks, dggdoc.slides.blocks_to_pptx, and
dggdoc.wiki.blocks_to_wikitext. The IR is the seam: any input reaches any
output.

Supported inputs (parsers auto-install their parser lib on first use; groff,
HTML, ODT, and wikitext are stdlib-only):
    .md .markdown .mdown .txt      Markdown (markdown-it-py)
    .tex .latex                    LaTeX (pylatexenc)
    .docx                          Word (python-docx)
    .odt                           OpenDocument / LibreOffice (stdlib)
    .html .htm .xhtml              HTML (stdlib)
    .wiki .mediawiki .wikitext .mw MediaWiki wikitext (stdlib)
    .roff .man .groff .tr .ms .me .mom .1-.9   groff/troff (stdlib)

Google Docs: export as .docx or .md first, then ingest the exported file.
"""
import os

from .common import esc, clean, ZWSP  # noqa: F401  (re-exported)

_MD_EXT = (".md", ".markdown", ".mdown", ".txt")
_TEX_EXT = (".tex", ".latex")
_HTML_EXT = (".html", ".htm", ".xhtml")
_WIKI_EXT = (".wiki", ".mediawiki", ".wikitext", ".mw")
_GROFF_EXT = (".roff", ".man", ".groff", ".tr", ".ms", ".me", ".mom",
              *(f".{i}" for i in range(1, 10)))


def blocks_from_file(path):
    """Parse a source file into (meta, blocks) by extension."""
    ext = os.path.splitext(path)[1].lower()
    if ext in _MD_EXT:
        from .markdown import blocks_from_markdown
        return blocks_from_markdown(_read(path))
    if ext in _TEX_EXT:
        from .latex import blocks_from_latex
        return blocks_from_latex(_read(path))
    if ext == ".docx":
        from .docx import blocks_from_docx
        return blocks_from_docx(path)
    if ext == ".odt":
        from .odt import blocks_from_odt
        return blocks_from_odt(path)
    if ext in _HTML_EXT:
        from .html import blocks_from_html
        return blocks_from_html(_read(path))
    if ext in _WIKI_EXT:
        from .wikitext import blocks_from_wikitext
        return blocks_from_wikitext(_read(path))
    if ext in _GROFF_EXT:
        from .groff import blocks_from_groff
        return blocks_from_groff(_read(path))
    raise SystemExit(
        f"Unsupported input type: {ext!r} (use .md, .tex, .docx, .odt, .html, "
        f".wiki, or a groff file)")


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()
