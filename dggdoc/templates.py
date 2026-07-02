#!/usr/bin/env python3
"""
Digital Ground Game -- document templates.

Content-free layout classes built on the brand layer (dggdoc.brand). Each takes
a meta dict and a list of IR blocks (see DGGDoc.render_blocks) and renders an
on-brand PDF. Content lives in the caller: a script, dggdoc.ingest, or your own
code.

    Report(meta, blocks)    multi-page: cover, running header/footer, page nums
    Memo(meta, blocks)      short brief: masthead, TO/FROM/DATE/RE header, body
    Pitch(meta, blocks)     outward pitch: masthead, big title, body, CTA close
    OnePager(meta, blocks)  masthead + body, warns if it spills past one page

meta keys by template (all strings, all optional unless noted):
    Report:   label, title*, subtitle, date, author
    Memo:     label, to, from, date, re*
    Pitch:    label, title*, subtitle, date, author, cta, contact_name,
              contact_email
    OnePager: label, title, subtitle
"""
from fpdf.enums import XPos, YPos

from .brand import (
    DGGDoc, lh_for, plain_text,
    BRAND, DARK, RED, INK, MUTED, PERI,
)

_FOREWORD_NAMES = {"foreword", "preface"}


def _split_foreword(blocks):
    """If the document opens with a Foreword/Preface section, split it off:
    returns (lead_blocks, foreword_blocks, rest). lead_blocks are any loose
    paragraphs before the foreword heading (affiliation lines and the like);
    the foreword body runs to the next heading. (None, None, blocks) when the
    first heading is not a foreword."""
    headings = ("h1", "h2", "h3")
    idx = next((i for i, (k, _) in enumerate(blocks) if k in headings), None)
    if idx is None or \
            plain_text(blocks[idx][1]).strip().lower() not in _FOREWORD_NAMES:
        return None, None, blocks
    end = next((i for i in range(idx + 1, len(blocks))
                if blocks[i][0] in headings), len(blocks))
    return blocks[:idx], blocks[idx + 1:end], blocks[end:]


class _RunningDoc(DGGDoc):
    """Shared flowing-document chrome: paint every page, and after page 1 draw
    a muted running header (wordmark left, doc title right) and a centered page
    number. Subclasses set self._running_title before build()."""

    _running_title = ""
    _header_y = 12.0

    def header(self):
        self.paint_page()
        if self.page_no() == 1:
            return
        y = self._header_y
        self.f("Cond", "B", 8, MUTED)
        self.text(self.l_margin, y, "DIGITAL GROUND GAME")
        self.rtext(y, self._running_title, 8, "Cond", "", MUTED)
        self.set_draw_color(*PERI)
        self.set_line_width(0.3)
        self.line(self.l_margin, y + 1.8, self.l_margin + self.CW, y + 1.8)
        self.set_y(self.t_margin)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_xy(self.l_margin, -14)
        self.f("Roboto", "", 8, MUTED)
        self.cell(self.CW, 5, str(self.page_no()), align="C")


class Report(_RunningDoc):
    """Multi-page report: cover page, then the block IR with auto page breaks."""

    def __init__(self, meta, blocks):
        super().__init__(margins=(18, 24, 18))
        self.meta = meta
        self.blocks = blocks
        self._running_title = meta.get("title", "")
        self._header_y = 13.0
        self.set_auto_page_break(True, margin=18)

    def cover(self, lead=None, foreword=None):
        m = self.meta
        self.add_page()
        self.set_y(40)
        ry = self.get_y()
        self.rule(ry, BRAND, 1.1)
        self.set_y(ry + 3.0)
        self.f("Cond", "B", 10, RED)
        self.set_x(self.l_margin)
        self.cell(self.CW, lh_for(10), m.get("label", "Report").upper(),
                  new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + 2.0)

        self.f("CondBlack", "", 30, DARK)
        self.set_x(self.l_margin)
        self.cell(self.CW, lh_for(30), "DIGITAL GROUND GAME",
                  new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + 6.0)

        self.f("CondBlack", "", 22, INK)
        self.set_x(self.l_margin)
        self.multi_cell(self.CW, lh_for(22), m.get("title", "Untitled"),
                        new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + 1.5)
        if m.get("subtitle"):
            self.para(m["subtitle"], self.l_margin, self.CW, 11, MUTED, gap=6.0)

        meta_line = "   ·   ".join(v for v in (m.get("author"), m.get("date")) if v)
        if meta_line:
            self.f("Roboto", "", 9, MUTED)
            self.set_x(self.l_margin)
            self.cell(self.CW, lh_for(9), meta_line,
                      new_x=XPos.LEFT, new_y=YPos.NEXT)

        # A leading Foreword/Preface section renders here on the title page:
        # loose lead-in lines muted, then the foreword under its own subhead.
        if lead or foreword:
            self.set_y(self.get_y() + 8)
        for kind, payload in lead or []:
            if kind == "p":
                self.para(payload, self.l_margin, self.CW, 9, MUTED, gap=1.2)
        if foreword:
            self.section("Foreword", self.l_margin, self.CW)
            self.render_blocks(foreword)

    def build(self):
        lead, foreword, rest = _split_foreword(self.blocks)
        self.cover(lead, foreword)
        self.add_page()
        self.render_blocks(rest)


class Memo(_RunningDoc):
    """Short memo / brief: masthead, TO/FROM/DATE/RE header block, body. No
    cover; running header/footer only if it spills to a second page."""

    def __init__(self, meta, blocks):
        super().__init__(margins=(16, 16, 16))
        self.meta = meta
        self.blocks = blocks
        self._running_title = meta.get("re", "")
        self.set_auto_page_break(True, margin=18)

    def memo_header(self):
        rows = [("TO", self.meta.get("to", "")),
                ("FROM", self.meta.get("from", "")),
                ("DATE", self.meta.get("date", "")),
                ("RE", self.meta.get("re", ""))]
        label_w = 16.0
        for label, value in rows:
            if not value:
                continue
            y = self.get_y()
            self.f("Cond", "B", 9, MUTED)
            self.text(self.l_margin, y + lh_for(9) * 0.74, label)
            self.f("Roboto", "B" if label == "RE" else "", 9.5, INK)
            self.set_xy(self.l_margin + label_w, y)
            self.multi_cell(self.CW - label_w, lh_for(9.5), value,
                            new_x=XPos.LEFT, new_y=YPos.NEXT)
        y = self.get_y() + 1.6
        self.set_draw_color(*PERI)
        self.set_line_width(0.35)
        self.line(self.l_margin, y, self.l_margin + self.CW, y)
        self.set_y(y + 3.0)

    def build(self):
        self.add_page()
        self.masthead(self.meta.get("label", "Memo"))
        self.set_y(self.get_y() + 1.5)
        self.memo_header()
        self.render_blocks(self.blocks)


class Pitch(_RunningDoc):
    """Outward-facing pitch: masthead, big statement title, subtitle, the body
    blocks, then a red-bar CTA box with the contact. The CTA is the page's one
    red accent; keep callout blocks out of pitch bodies on the same page."""

    def __init__(self, meta, blocks):
        super().__init__(margins=(16, 14, 16))
        self.meta = meta
        self.blocks = blocks
        self._running_title = meta.get("title", "")
        self.set_auto_page_break(True, margin=18)

    def build(self):
        m = self.meta
        self.add_page()
        self.masthead(m.get("label", "Pitch"))
        self.set_y(self.get_y() + 2.0)

        self.f("CondBlack", "", 19, INK)
        self.set_x(self.l_margin)
        self.multi_cell(self.CW, lh_for(19), m.get("title", "Untitled"),
                        new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + 0.4)
        if m.get("subtitle"):
            self.para(m["subtitle"], self.l_margin, self.CW, 10, MUTED, gap=2.4)
        else:
            self.set_y(self.get_y() + 1.6)

        self.render_blocks(self.blocks)

        cta = m.get("cta", "Ready to talk?")
        contact_bits = [b for b in (m.get("contact_name"),
                                    m.get("contact_email")) if b]
        box = [(cta.upper(), "Cond", "B", 10.5, RED)]
        if contact_bits:
            name, email = (m.get("contact_name", ""), m.get("contact_email", ""))
            line = f"Reply to **{name}**" if name else "Reply"
            if email:
                line += f" at [{email}](mailto:{email})"
            line += "."
            box.append((line, "Roboto", "", 9.5, INK))
        self.set_y(self.get_y() + 2.0)
        self.ensure_space(24)
        self.accent_box(box, self.l_margin, self.CW, gap=3.0)


class OnePager(DGGDoc):
    """Generic one-pager: masthead, optional title/subtitle, body blocks on a
    single fixed page. If the content runs past one page it still renders (auto
    break), but build() sets self.overflowed so callers can warn."""

    def __init__(self, meta, blocks):
        super().__init__(margins=(16, 14, 16))
        self.meta = meta
        self.blocks = blocks
        self.overflowed = False
        self.set_auto_page_break(True, margin=16)

    def header(self):
        self.paint_page()

    def build(self):
        m = self.meta
        self.add_page()
        self.masthead(m.get("label", "One-Pager"))
        self.set_y(self.get_y() + 1.5)
        if m.get("title"):
            self.f("CondBlack", "", 19, INK)
            self.set_x(self.l_margin)
            self.multi_cell(self.CW, lh_for(19), m["title"],
                            new_x=XPos.LEFT, new_y=YPos.NEXT)
            self.set_y(self.get_y() + 0.4)
        if m.get("subtitle"):
            self.para(m["subtitle"], self.l_margin, self.CW, 10, MUTED, gap=2.4)
        self.render_blocks(self.blocks)
        self.overflowed = self.page_no() > 1
