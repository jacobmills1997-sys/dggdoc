#!/usr/bin/env python3
"""OpenDocument .odt -> block IR (stdlib: zipfile + ElementTree)."""
import zipfile
import xml.etree.ElementTree as ET

from .common import esc, clean

NS = {
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "xlink": "http://www.w3.org/1999/xlink",
    "dc": "http://purl.org/dc/elements/1.1/",
    "meta": "urn:oasis:names:tc:opendocument:xmlns:meta:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
}


def _q(name):
    pfx, local = name.split(":")
    return "{" + NS[pfx] + "}" + local


# Inline elements whose content must not leak into body text.
_SKIP_INLINE = {_q("office:annotation"), _q("text:tracked-changes"),
                _q("text:note")}
_SPACE_LIKE = {_q("text:s"), _q("text:tab"), _q("text:line-break")}


def _norm(style_name):
    # ODT encodes spaces in style names as "_20_" ("Text_20_body").
    return (style_name or "").replace("_20_", " ").strip().lower()


def blocks_from_odt(path):
    with zipfile.ZipFile(path) as zf:
        content = ET.fromstring(zf.read("content.xml"))
        roots = [content]
        for member in ("styles.xml",):
            try:
                roots.append(ET.fromstring(zf.read(member)))
            except KeyError:
                pass
        meta = {}
        try:
            mroot = ET.fromstring(zf.read("meta.xml"))
            title = clean(mroot.findtext(".//dc:title", "", NS))
            author = clean(mroot.findtext(".//dc:creator", "", NS) or
                           mroot.findtext(".//meta:initial-creator", "", NS))
            if title:
                meta["title"] = title
            if author:
                meta["author"] = author
        except KeyError:
            pass

    # Style tables: span formatting, paragraph parents, list numbering.
    span_raw = {}     # name -> (bold|None, italic|None, parent)
    para_parent = {}  # paragraph style name -> parent style name
    for root in roots:
        for st in root.iter(_q("style:style")):
            name = st.get(_q("style:name"))
            if not name:
                continue
            family = st.get(_q("style:family"))
            parent = st.get(_q("style:parent-style-name")) or ""
            if family == "paragraph":
                para_parent[name] = parent
                continue
            if family != "text":
                continue
            bold = italic = None
            tp = st.find(_q("style:text-properties"))
            if tp is not None:
                w = tp.get(_q("fo:font-weight"))
                if w is not None:
                    bold = w == "bold" or (w.isdigit() and int(w) >= 600)
                fs = tp.get(_q("fo:font-style"))
                if fs is not None:
                    italic = fs in ("italic", "oblique")
            span_raw[name] = (bold, italic, parent)

    list_style_kind = {}  # list style name -> "ul" | "ol"
    for root in roots:
        for ls in root.iter(_q("text:list-style")):
            name = ls.get(_q("style:name"))
            if name:
                numbered = any(c.tag == _q("text:list-level-style-number")
                               for c in ls)
                list_style_kind[name] = "ol" if numbered else "ul"

    def span_flags(name):
        entry = span_raw.get(name)
        if not entry:
            return False, False
        bold, italic, parent = entry
        pentry = span_raw.get(parent)  # parent followed one level only
        if pentry:
            bold = pentry[0] if bold is None else bold
            italic = pentry[1] if italic is None else italic
        return bool(bold), bool(italic)

    def fmt(s, bold, italic):
        s = esc(s)
        if not s.strip():
            return s
        if bold:
            s = "**" + s + "**"
        if italic:
            s = "__" + s + "__"
        return s

    def inline(el, bold=False, italic=False):
        out = []
        if el.text:
            out.append(fmt(el.text, bold, italic))
        for child in el:
            tag = child.tag
            if tag in _SKIP_INLINE or tag.startswith("{" + NS["draw"] + "}"):
                pass
            elif tag == _q("text:span"):
                b, i = span_flags(child.get(_q("text:style-name")))
                out.append(inline(child, bold or b, italic or i))
            elif tag == _q("text:a"):
                url = child.get(_q("xlink:href")) or ""
                body = clean(inline(child, bold, italic))
                out.append(f"[{body}]({url})" if url and body else body)
            elif tag in _SPACE_LIKE:
                out.append(" ")
            else:
                out.append(inline(child, bold, italic))
            if child.tail:
                out.append(fmt(child.tail, bold, italic))
        return "".join(out)

    def para_text(el):
        return clean(inline(el))

    def para_kind(el):
        sname = el.get(_q("text:style-name")) or ""
        names = (_norm(sname), _norm(para_parent.get(sname, "")))
        if "title" in names:
            return "h1"
        if any("quotation" in n or "quote" in n for n in names):
            return "note"
        return "p"

    def collect_items(list_el, items):
        # Flatten nested lists into one level of items.
        for item in list_el:
            if item.tag not in (_q("text:list-item"), _q("text:list-header")):
                continue
            parts = []
            for child in item:
                if child.tag in (_q("text:p"), _q("text:h")):
                    t = para_text(child)
                    if t:
                        parts.append(t)
                elif child.tag == _q("text:list"):
                    if parts:
                        items.append(clean(" ".join(parts)))
                        parts = []
                    collect_items(child, items)
            if parts:
                items.append(clean(" ".join(parts)))

    blocks = []
    pending = None  # (kind, [items]) so consecutive lists join one block

    def flush_list():
        nonlocal pending
        if pending:
            blocks.append(pending)
            pending = None

    def walk(el):
        nonlocal pending
        for child in el:
            tag = child.tag
            if tag == _q("text:h"):
                flush_list()
                lvl = child.get(_q("text:outline-level")) or "1"
                lvl = int(lvl) if lvl.isdigit() else 1
                kind = "h1" if lvl <= 1 else "h2" if lvl == 2 else "h3"
                t = para_text(child)
                if t:
                    blocks.append((kind, t))
            elif tag == _q("text:p"):
                flush_list()
                t = para_text(child)
                if t:
                    blocks.append((para_kind(child), t))
            elif tag == _q("text:list"):
                kind = list_style_kind.get(
                    child.get(_q("text:style-name")), "ul")
                items = []
                collect_items(child, items)
                if not items:
                    continue
                if pending and pending[0] == kind:
                    pending[1].extend(items)
                else:
                    flush_list()
                    pending = (kind, items)
            elif tag == _q("table:table"):
                flush_list()
                rows = []
                for tr in child.iter(_q("table:table-row")):
                    rows.append([clean(" ".join(para_text(p)
                                                for p in tc.iter(_q("text:p"))))
                                 for tc in tr.findall(_q("table:table-cell"))])
                if rows:
                    blocks.append(("table",
                                   {"header": rows[0], "rows": rows[1:]}))
            elif tag == _q("text:table-of-content"):
                continue
            elif tag == _q("text:section"):
                flush_list()
                walk(child)
            # anything else (frames, tracked changes, decls) is ignored

    body = content.find(_q("office:body"))
    text_root = body.find(_q("office:text")) if body is not None else None
    if text_root is not None:
        walk(text_root)
    flush_list()
    return meta, blocks
