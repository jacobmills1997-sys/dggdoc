#!/usr/bin/env python3
"""Word .docx -> block IR (python-docx). Embedded images become img blocks."""
from ..brand import ensure_package
from .common import esc, clean


def blocks_from_docx(path):
    ensure_package("docx", "python-docx")
    from docx import Document
    from docx.oxml.ns import qn
    from docx.oxml.text.paragraph import CT_P
    from docx.oxml.table import CT_Tbl
    from docx.text.paragraph import Paragraph
    from docx.text.run import Run
    from docx.table import Table

    doc = Document(path)
    meta = {}
    # Google Docs exports stamp a generic core title; ignore it so the real
    # in-body title (leading Heading 1) gets lifted instead.
    junk = {"word document", "document", "untitled", "untitled document"}
    title = (doc.core_properties.title or "").strip()
    if title and title.lower() not in junk:
        meta["title"] = title
    if doc.core_properties.author:
        meta["author"] = doc.core_properties.author

    def run_md(run):
        t = esc(run.text)
        if not t.strip():
            return t
        if run.bold:
            t = "**" + t + "**"
        if run.italic:
            t = "__" + t + "__"
        return t

    def para_md(p):
        out = []
        for child in p._p:
            if child.tag == qn("w:r"):
                out.append(run_md(Run(child, p)))
            elif child.tag == qn("w:hyperlink"):
                rid = child.get(qn("r:id"))
                url = ""
                if rid and rid in p.part.rels:
                    url = p.part.rels[rid].target_ref
                inner = clean("".join(esc(Run(rr, p).text)
                                      for rr in child.findall(qn("w:r"))))
                out.append(f"[{inner}]({url})" if url and inner else inner)
        return clean("".join(out))

    def images_of(p):
        """Bytes of every inline picture in the paragraph (DrawingML blips)."""
        out = []
        for blip in p._p.findall(".//" + qn("a:blip")):
            rid = blip.get(qn("r:embed"))
            if rid and rid in p.part.rels:
                try:
                    out.append(p.part.rels[rid].target_part.blob)
                except (AttributeError, KeyError):
                    continue
        return out

    def kind_of(p):
        name = (p.style.name or "").lower()
        if name.startswith("heading"):
            digits = "".join(c for c in name if c.isdigit())
            lvl = int(digits) if digits else 1
            return "h1" if lvl == 1 else "h2" if lvl == 2 else "h3"
        if name == "title":
            return "h1"
        if "quote" in name:  # Word 'Quote' / 'Intense Quote' -> outlined note
            return "note"
        num = p._p.find(qn("w:pPr"))
        has_num = num is not None and num.find(qn("w:numPr")) is not None
        if "number" in name:
            return "ol"
        if "bullet" in name or (has_num and "list" in name):
            return "ul"
        if has_num:
            return "ul"
        return "p"

    blocks = []
    pending = None  # (kind, [items]) for consecutive list paragraphs

    def flush_list():
        nonlocal pending
        if pending:
            blocks.append((pending[0], pending[1]))
            pending = None

    def handle_paragraph(p):
        nonlocal pending
        kind = kind_of(p)
        md = para_md(p)
        imgs = images_of(p)
        if kind in ("ul", "ol"):
            if md:
                if pending and pending[0] == kind:
                    pending[1].append(md)
                else:
                    flush_list()
                    pending = (kind, [md])
            if imgs:
                flush_list()
                blocks.extend(("img", {"data": d}) for d in imgs)
            return
        flush_list()
        if md:
            blocks.append((kind, md))
        blocks.extend(("img", {"data": d}) for d in imgs)

    # Walk the body in document order so tables interleave with paragraphs.
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            handle_paragraph(Paragraph(child, doc))
        elif isinstance(child, CT_Tbl):
            flush_list()
            trows = Table(child, doc).rows
            if trows:
                header = [clean(c.text) for c in trows[0].cells]
                body = [[clean(c.text) for c in r.cells] for r in trows[1:]]
                blocks.append(("table", {"header": header, "rows": body}))
    flush_list()
    return meta, blocks
