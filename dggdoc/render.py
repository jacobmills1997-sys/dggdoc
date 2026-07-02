#!/usr/bin/env python3
"""
Digital Ground Game -- template dispatch: (meta, blocks, template) -> file.

The one place that knows every output target. Templates:
    report    multi-page PDF (cover, running header/footer)
    memo      short PDF (TO/FROM/DATE/RE header)
    brief     memo with the "Brief" masthead label
    pitch     outward pitch PDF (big title, CTA close)
    onepager  single-page PDF (warns on stderr if content spills)
    slides    themed .pptx deck
    wikitext  MediaWiki page body (.wiki), for the org wiki
"""
import sys

TEMPLATES = ("report", "memo", "brief", "pitch", "onepager", "slides",
             "wikitext")

# Output extension per template (default is pdf).
EXT = {"slides": "pptx", "wikitext": "wiki"}


def build_doc(meta, blocks, template, out_path):
    """Render blocks through a template to out_path. meta is the generic
    ingest meta (title/subtitle/author/date/label + template extras); each
    template maps it to its own header fields."""
    if template not in TEMPLATES:
        raise ValueError(f"Unknown template {template!r} (use one of {TEMPLATES})")

    if template == "slides":
        from .slides import blocks_to_pptx
        blocks_to_pptx(meta, blocks, out_path)
        return
    if template == "wikitext":
        from .wiki import blocks_to_wikitext
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(blocks_to_wikitext(meta, blocks))
        return

    from . import templates as T
    if template in ("memo", "brief"):
        m = {"label": meta.get("label", "Brief" if template == "brief" else "Memo"),
             "to": meta.get("to", "Team"),
             "from": meta.get("author", "Digital Ground Game"),
             "date": meta.get("date", ""),
             "re": meta.get("title", "Untitled")}
        pdf = T.Memo(m, blocks)
    elif template == "pitch":
        m = {"label": meta.get("label", "Pitch"), **meta}
        pdf = T.Pitch(m, blocks)
    elif template == "onepager":
        m = {"label": meta.get("label", "One-Pager"), **meta}
        pdf = T.OnePager(m, blocks)
    else:
        m = {"label": meta.get("label", "Report"),
             "title": meta.get("title", "Untitled"),
             "subtitle": meta.get("subtitle", ""),
             "date": meta.get("date", ""),
             "author": meta.get("author", "Digital Ground Game")}
        pdf = T.Report(m, blocks)

    pdf.build()
    pdf.output(out_path)
    if getattr(pdf, "overflowed", False):
        print(f"warning: one-pager content spilled past one page ({out_path})",
              file=sys.stderr)
