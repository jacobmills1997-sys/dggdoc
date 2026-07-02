#!/usr/bin/env python3
"""HTML -> block IR (stdlib html.parser). Handles Google Docs HTML export."""
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from .common import esc, clean

_H = {"h1": "h1", "h2": "h2", "h3": "h3", "h4": "h3", "h5": "h3", "h6": "h3"}


def _unwrap_google(href):
    """Google Docs wraps links in https://www.google.com/url?q=REAL&..."""
    try:
        parts = urlsplit(href)
    except ValueError:
        return href
    if parts.netloc.endswith("google.com") and parts.path == "/url":
        real = parse_qs(parts.query).get("q")
        if real and real[0]:
            return real[0]
    return href


def _span_flags(style):
    s = (style or "").lower().replace(" ", "")
    bold = re.search(r"font-weight:(bold|[6-9]00)", s) is not None
    italic = "font-style:italic" in s
    return bold, italic


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.blocks = []
        self.buf = []          # inline pieces of the current run
        self.links = []        # <a> stack: (href, start index into buf)
        self.spans = []        # styled <span> stack: (bold, italic)
        self.bold = self.italic = self.under = self.strike = 0
        self.heading = None
        self.quote = 0
        self.pre = 0
        self.pre_buf = []
        self.list_kind = None
        self.list_depth = 0
        self.items = []
        self.li = 0
        self.table = 0
        self.trows = []
        self.row = None
        self.cell = False
        self.skip = 0          # script/style depth
        self.in_head = False
        self.in_title = False
        self.title_buf = []

    def _flush(self):
        text = clean("".join(self.buf))
        self.buf = []
        self.links = []
        return text

    def _boundary(self):
        """Close the current inline run at a block edge."""
        if self.heading or self.quote or self.li or self.cell:
            if self.buf:
                self.buf.append(" ")
            return
        text = self._flush()
        if text:
            self.blocks.append(("p", text))

    def _end_cell(self):
        if self.cell and self.row is not None:
            self.row.append(self._flush())
        self.cell = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
            return
        if self.skip:
            return
        a = dict(attrs)
        if tag == "head":
            self.in_head = True
        elif tag == "body":
            self.in_head = False
        elif tag == "title":
            self.in_title = True
        elif tag in _H:
            self._boundary()
            self.heading = _H[tag]
        elif tag == "p":
            self._boundary()
        elif tag == "br":
            self.buf.append(" ")
        elif tag in ("ul", "ol"):
            self._boundary()
            if self.list_depth == 0:  # nested lists flatten into the outer one
                self.list_kind = "ol" if tag == "ol" else "ul"
                self.items = []
            self.list_depth += 1
        elif tag == "li":
            text = self._flush()  # closes a previous <li> with no end tag
            if text and self.list_depth:
                self.items.append(text)
            self.li += 1
        elif tag == "blockquote":
            self._boundary()
            self.quote += 1
        elif tag == "pre":
            self._boundary()
            self.pre += 1
        elif tag == "table":
            self._boundary()
            if self.table == 0:
                self.trows = []
            self.table += 1
        elif tag == "tr":
            if self.table:
                self._end_cell()
                self.row = []
        elif tag in ("td", "th"):
            if self.table:
                self._end_cell()
                if self.row is None:
                    self.row = []
                self.cell = True
        elif tag == "a":
            self.links.append((_unwrap_google(a.get("href") or ""),
                               len(self.buf)))
        elif tag in ("strong", "b"):
            self.bold += 1
        elif tag in ("em", "i"):
            self.italic += 1
        elif tag == "u":
            self.under += 1
        elif tag in ("s", "del", "strike"):
            self.strike += 1
        elif tag == "span":
            b, i = _span_flags(a.get("style"))
            self.spans.append((b, i))
            self.bold += b
            self.italic += i
        # div/section/article/... are transparent; hr/img are ignored

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == "head":
            self.in_head = False
        elif tag == "title":
            self.in_title = False
        elif tag in _H:
            text = self._flush()
            kind, self.heading = self.heading, None
            if kind and text:
                self.blocks.append((kind, text))
        elif tag == "p":
            self._boundary()
        elif tag == "li":
            if self.li:
                self.li -= 1
                text = self._flush()
                if text and self.list_depth:
                    self.items.append(text)
        elif tag in ("ul", "ol"):
            if self.list_depth:
                self.list_depth -= 1
                if self.list_depth == 0:
                    text = self._flush()
                    if text:
                        self.items.append(text)
                    if self.items:
                        self.blocks.append((self.list_kind, self.items))
                    self.list_kind, self.items = None, []
        elif tag == "blockquote":
            if self.quote:
                self.quote -= 1
                if self.quote == 0:
                    text = self._flush()
                    if text:
                        self.blocks.append(("note", text))
        elif tag == "pre":
            if self.pre:
                self.pre -= 1
                if self.pre == 0:
                    text = "".join(self.pre_buf).strip("\n").rstrip()
                    self.pre_buf = []
                    if text.strip():
                        self.blocks.append(("note", esc(text)))
        elif tag == "tr":
            if self.table:
                self._end_cell()
                if self.row is not None:
                    self.trows.append(self.row)
                self.row = None
        elif tag in ("td", "th"):
            self._end_cell()
        elif tag == "table":
            if self.table:
                self.table -= 1
                if self.table == 0:
                    self._end_cell()
                    if self.row is not None:
                        self.trows.append(self.row)
                        self.row = None
                    rows = [r for r in self.trows if any(r)]
                    if rows:
                        self.blocks.append(
                            ("table", {"header": rows[0], "rows": rows[1:]}))
        elif tag == "a":
            if self.links:
                href, start = self.links.pop()
                start = min(start, len(self.buf))
                inner = clean("".join(self.buf[start:]))
                del self.buf[start:]
                # Fragment-only hrefs (Google Docs TOC anchors) have no PDF
                # destination; fpdf2 errors on unknown named links. Keep text.
                if href and inner and not href.startswith("#"):
                    self.buf.append(f"[{inner}]({href})")
                elif inner:
                    self.buf.append(inner)
        elif tag in ("strong", "b"):
            self.bold = max(0, self.bold - 1)
        elif tag in ("em", "i"):
            self.italic = max(0, self.italic - 1)
        elif tag == "u":
            self.under = max(0, self.under - 1)
        elif tag in ("s", "del", "strike"):
            self.strike = max(0, self.strike - 1)
        elif tag == "span":
            if self.spans:
                b, i = self.spans.pop()
                self.bold = max(0, self.bold - b)
                self.italic = max(0, self.italic - i)

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_title:
            self.title_buf.append(data)
            return
        if self.in_head:
            return
        if self.pre:
            self.pre_buf.append(data)
            return
        if self.table and not self.cell:
            return
        s = esc(data)
        if s.strip():
            if self.bold:
                s = "**" + s + "**"
            if self.italic:
                s = "__" + s + "__"
            if self.under:
                s = "--" + s + "--"
            if self.strike:
                s = "~~" + s + "~~"
        self.buf.append(s)


def blocks_from_html(text):
    p = _Parser()
    p.feed(text)
    p.close()
    leftover = p._flush()  # text after the last closed block element
    if leftover:
        p.blocks.append((p.heading or "p", leftover))
    if p.list_kind and p.items:
        p.blocks.append((p.list_kind, p.items))
    meta = {}
    title = clean("".join(p.title_buf))
    if title:
        meta["title"] = title
    return meta, p.blocks
