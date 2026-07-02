#!/usr/bin/env python3
"""Markdown -> block IR (markdown-it-py).

Blockquotes map to the outlined "note" box; a GitHub-style alert tag on the
first line picks the box: > [!IMPORTANT] / [!WARNING] / [!CAUTION] -> red-bar
callout, > [!NOTE] / [!TIP] -> note. The tag is stripped from the text.
"""
import re

from ..brand import ensure_package
from .common import esc, clean

_ALERT_RE = re.compile(r"^\[!(\w+)\]\s*")
_CALLOUT_TAGS = {"IMPORTANT", "WARNING", "CAUTION"}


def blocks_from_markdown(text):
    ensure_package("markdown_it", "markdown-it-py")
    from markdown_it import MarkdownIt
    from markdown_it.tree import SyntaxTreeNode

    # commonmark + GFM tables + strikethrough, but NOT linkify (avoids the extra
    # linkify-it-py dependency; explicit [text](url) links still work).
    md = MarkdownIt("commonmark").enable(["table", "strikethrough"])
    tree = SyntaxTreeNode(md.parse(text))

    def inline(node):
        t = node.type
        if t in ("text", "code_inline"):
            return esc(node.content)
        if t in ("softbreak", "hardbreak"):
            return " "
        kids = "".join(inline(c) for c in node.children)
        if t == "strong":
            return "**" + kids + "**"
        if t == "em":
            return "__" + kids + "__"
        if t == "s":
            return "~~" + kids + "~~"
        if t == "link":
            href = node.attrs.get("href", "")
            # In-page anchors have no PDF destination; fpdf2 errors on them.
            if not href or href.startswith("#"):
                return kids
            return f"[{kids}]({href})"
        if t == "image":
            return esc(node.attrs.get("alt", "") or "")
        return kids or esc(getattr(node, "content", "") or "")

    def text_of(node):
        return clean("".join(inline(c) for c in node.children))

    def item_text(li):
        parts = [text_of(c) for c in li.children if c.type == "paragraph"]
        return clean(" ".join(p for p in parts if p))

    blocks = []

    def emit(node):
        t = node.type
        if t == "heading":
            lvl = int(node.tag[1])
            kind = "h1" if lvl == 1 else "h2" if lvl == 2 else "h3"
            blocks.append((kind, text_of(node)))
        elif t == "paragraph":
            txt = text_of(node)
            if txt:
                blocks.append(("p", txt))
        elif t == "bullet_list":
            blocks.append(("ul", [item_text(li) for li in node.children]))
        elif t == "ordered_list":
            blocks.append(("ol", [item_text(li) for li in node.children]))
        elif t == "blockquote":
            txt = clean(" ".join(text_of(c) for c in node.children
                                 if c.type == "paragraph"))
            if txt:
                kind = "note"
                m = _ALERT_RE.match(txt)
                if m:
                    txt = txt[m.end():]
                    if m.group(1).upper() in _CALLOUT_TAGS:
                        kind = "callout"
                if txt:
                    blocks.append((kind, txt))
        elif t == "table":
            header, rows = [], []
            for part in node.children:  # thead / tbody
                for tr in part.children:
                    cells = [text_of(cell) for cell in tr.children]
                    if part.type == "thead":
                        header = cells
                    else:
                        rows.append(cells)
            blocks.append(("table", {"header": header, "rows": rows}))
        elif t in ("fence", "code_block"):
            blocks.append(("note", esc(node.content.rstrip())))
        elif t == "hr":
            pass
        else:
            for c in node.children:
                emit(c)

    for node in tree.children:
        emit(node)
    return {}, blocks
