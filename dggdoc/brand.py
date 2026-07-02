#!/usr/bin/env python3
"""
Digital Ground Game -- shared PDF styleguide / base library.

This is the brand layer every DGG document (one-pager, memo, brief, report)
builds on. It owns the palette, the type system, and the layout primitives so
individual documents only supply content. See STYLEGUIDE.md for the human-
readable spec; this module is the machine-enforced version of it.

Reproduces the DGG web brand (digitalgroundgame.org): Roboto Condensed for
headings/wordmark, Roboto for body, brand-blue structure, one red accent per
page, understated.

Usage:
    from dggdoc import DGGDoc, BRAND, INK, MUTED, RED, lh_for, safe_name

    class MyDoc(DGGDoc):
        def build(self):
            self.add_page()
            self.paint_page()          # brand background
            self.masthead("Memo")
            self.section("Heading", self.l_margin, self.CW)
            self.para("Body text.", self.l_margin, self.CW)

Self-sustaining: paths are anchored to THIS file, so the bundled dggdoc/fonts
resolves regardless of the importing script's location or the cwd. If fpdf2 is
missing it is auto-installed on first import.

Requires: fpdf2 (auto-installed). Fonts in ./fonts ship inside the package.
"""
import os
import re
import subprocess
import sys


def ensure_package(import_name, pip_name=None):
    """Import a module, auto-installing it into the current interpreter if absent.

    Returns the imported module. Tries a plain install first (correct inside a
    venv), then a --user install. If both fail (e.g. an externally-managed system
    Python under PEP 668), exits with the manual command instead of a raw
    traceback. Used for fpdf2 here and for the optional ingester parsers
    (markdown-it-py, python-docx, pylatexenc) which install only when used."""
    pip_name = pip_name or import_name
    try:
        return __import__(import_name)
    except ModuleNotFoundError:
        pass
    print(f"{pip_name} not found; installing it...", file=sys.stderr)
    for extra in ([], ["--user"]):
        cmd = [sys.executable, "-m", "pip", "install", "--quiet", *extra, pip_name]
        try:
            subprocess.run(cmd, check=True)
            return __import__(import_name)
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    raise SystemExit(
        f"Could not auto-install {pip_name}. Install it manually, e.g.:\n"
        f"    python3 -m venv .venv && . .venv/bin/activate && pip install {pip_name}\n"
        f"or:  pip install --user {pip_name}")


ensure_package("fpdf", "fpdf2")

from fpdf import FPDF
from fpdf.enums import XPos, YPos, MethodReturnValue, TableBordersLayout
from fpdf.fonts import FontFace

# ---- Paths (anchored to this module, not the caller's cwd) ---------------
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")

FONT_FILES = {
    ("Roboto", ""): "Roboto-Regular.ttf",
    ("Roboto", "B"): "Roboto-Bold.ttf",
    ("Roboto", "I"): "Roboto-Italic.ttf",
    # no BoldItalic file shipped; fall back to Bold so **__x__** spans render
    ("Roboto", "BI"): "Roboto-Bold.ttf",
    ("Cond", ""): "RobotoCondensed-Regular.ttf",
    ("Cond", "B"): "RobotoCondensed-Bold.ttf",
    ("CondBlack", ""): "RobotoCondensed-Black.ttf",
}

MD_LINK_RE = re.compile(r"\[([^][]+)\]\([^()]+\)")
MD_INLINE_RE = re.compile(r"\*\*|__|~~|--")


def plain_text(s):
    """Strip inline markdown markers and links for contexts that render text
    plain (headings, titles). Literal marker chars from sources survive: the
    ingesters ZWSP-escape them, so the 2-char patterns here never match."""
    s = MD_LINK_RE.sub(r"\1", s or "")
    return MD_INLINE_RE.sub("", s)


# Roboto carries no emoji/pictograph glyphs; drop them for PDF output (slides
# and wiki keep them -- their renderers have emoji fonts). Arrows get an ASCII
# stand-in instead of vanishing.
PDF_CHAR_SUBS = {"→": "->", "←": "<-", "↔": "<->"}
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FBFF"       # emoji, symbols, extended pictographs
    "☀-➿"                # misc symbols + dingbats
    "⬀-⯿"                # misc symbols and arrows (incl. stars)
    "︎️‍]")         # variation selectors + ZWJ


def pdf_safe(s):
    for ch, sub in PDF_CHAR_SUBS.items():
        s = s.replace(ch, sub)
    return EMOJI_RE.sub("", s).strip()

# ---- Brand palette (from the site's CSS variables) -----------------------
BRAND = (17, 68, 255)     # --color-brand-blue #1144ff
DARK = (18, 62, 222)      # --color-dark-blue  #123ede
RED = (255, 15, 67)       # --color-accent-red #ff0f43  (one element per page)
INK = (36, 36, 36)        # --color-charcoal   #242424
PAPER = (251, 252, 255)   # --color-near-white-blue #fbfcff
PERI = (166, 185, 255)    # light periwinkle   #a6b9ff  (rules, outlines)
MUTED = (91, 100, 114)    # secondary text     #5b6472
WHITE = (255, 255, 255)

# ---- Canonical brand links -----------------------------------------------
DGG_URL = "https://digitalgroundgame.org"

PT = 0.352778  # mm per pt


def lh_for(size):
    """Line height in mm for a given point size (1.30 leading)."""
    return size * PT * 1.30


def safe_name(name):
    """Filesystem-safe slug for output filenames."""
    return "".join(c for c in name if c.isalnum() or c in "-_") or "doc"


def check_fonts():
    """Raise with a clear message if any bundled font file is missing."""
    missing = [fn for fn in FONT_FILES.values()
               if not os.path.exists(os.path.join(FONTS, fn))]
    if missing:
        raise SystemExit(
            f"Missing font files in {FONTS}:\n  " + "\n  ".join(missing) +
            "\nThe fonts folder must sit inside the dggdoc package.")


class DGGDoc(FPDF):
    """Base document carrying the DGG brand and layout primitives.

    Subclass and implement build(). The base sets Letter/portrait, the standard
    margins, registers the brand fonts, and exposes the primitives below. It does
    NOT add a page or paint a background for you -- call add_page() + paint_page()
    (or override header()/footer() for running elements) so fixed-layout docs and
    flowing multi-page docs can each do the right thing."""

    def __init__(self, *, page_format="Letter", margins=(16, 14, 16)):
        super().__init__(orientation="P", unit="mm", format=page_format)
        check_fonts()
        for (family, style), fn in FONT_FILES.items():
            self.add_font(family, style, os.path.join(FONTS, fn))
        left, top, right = margins
        self.set_margins(left, top, right)
        self.CW = self.w - self.l_margin - self.r_margin
        self.MARKDOWN_LINK_COLOR = BRAND

    # ---- page background --------------------------------------------------
    def paint_page(self):
        """Fill the current page with the brand paper color. Call right after
        add_page() for fixed-layout docs; flowing docs can call it from header()."""
        self.set_fill_color(*PAPER)
        self.rect(0, 0, self.w, self.h, style="F")

    # ---- low-level helpers ------------------------------------------------
    def f(self, family, style, size, color=INK):
        self.set_font(family, style, size)
        self.set_text_color(*color)

    def para(self, text, x, w, size=9.5, color=INK, family="Roboto", style="",
             gap=1.6, lh=None, align="L"):
        lh = lh or lh_for(size)
        self.f(family, style, size, color)
        self.set_xy(x, self.get_y())
        self.multi_cell(w, lh, text, markdown=True, align=align,
                        new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + gap)

    def measure(self, text, w, size=9.5, family="Roboto", style=""):
        # fpdf2's dry_run doesn't roll back link annotations (it aliases rather
        # than copies the page's annots list), so strip markdown links before
        # measuring to avoid leaving stray, mispositioned clickable rects behind.
        self.f(family, style, size)
        plain = MD_LINK_RE.sub(r"\1", text)
        return self.multi_cell(w, lh_for(size), plain, markdown=True,
                               dry_run=True, output=MethodReturnValue.HEIGHT)

    def bullets(self, items, x, w, size=9, color=INK, numbered=False, gap=0.8):
        lh = lh_for(size)
        indent = 4.4
        for i, it in enumerate(items):
            y0 = self.get_y()
            self.f("Roboto", "", size, color)
            self.set_xy(x + indent, y0)
            self.multi_cell(w - indent, lh, it, markdown=True, align="L",
                            new_x=XPos.LEFT, new_y=YPos.NEXT)
            marker = (f"{i + 1}." if numbered else "•")
            self.f("Roboto", "B" if numbered else "", size, color)
            self.text(x, y0 + lh * 0.74, marker)
            self.set_y(self.get_y() + gap)

    def h1(self, title, x=None, w=None, gap=2.4):
        """Page-level heading: Cond Black over a brand-blue rule. One tier above
        section() (which is the H2)."""
        x = self.l_margin if x is None else x
        w = self.CW if w is None else w
        self.f("CondBlack", "", 15, INK)
        self.set_xy(x, self.get_y())
        self.cell(w, lh_for(15), title, new_x=XPos.LEFT, new_y=YPos.NEXT)
        y = self.get_y() + 0.6
        self.set_draw_color(*BRAND)
        self.set_line_width(0.6)
        self.line(x, y, x + w, y)
        self.set_y(y + gap)

    def section(self, title, x, w, link=None):
        size = 10.5
        self.f("Cond", "B", size, BRAND)
        self.set_xy(x, self.get_y())
        self.cell(w, lh_for(size), title.upper(),
                  link=link, new_x=XPos.LEFT, new_y=YPos.NEXT)
        y = self.get_y() + 1.0
        self.set_draw_color(*PERI)
        self.set_line_width(0.35)
        self.line(x, y, x + w, y)
        self.set_y(y + 1.6)

    def ensure_space(self, need_mm):
        """Break to a new page if less than need_mm remains, so a heading (or
        other block) is not left orphaned at the foot of a page. No-op when auto
        page break is off (fixed-layout docs manage their own y)."""
        if self.auto_page_break and self.get_y() + need_mm > self.page_break_trigger:
            self.add_page()

    def block_table(self, header, rows, x=None, w=None):
        """Render a table: brand-blue heading row (white bold), charcoal body,
        thin periwinkle horizontal rules. header is a list of cell strings (or
        empty/None for no heading row); rows is a list of lists of strings."""
        x = self.l_margin if x is None else x
        w = self.CW if w is None else w
        self.ensure_space(14)
        self.set_xy(x, self.get_y())
        self.f("Roboto", "", 8.5, INK)
        self.set_draw_color(*PERI)
        self.set_line_width(0.2)
        head_style = FontFace(emphasis="BOLD", color=WHITE, fill_color=BRAND)
        with self.table(width=w, first_row_as_headings=bool(header),
                        headings_style=head_style,
                        borders_layout=TableBordersLayout.HORIZONTAL_LINES,
                        line_height=lh_for(8.5) * 1.5, markdown=True,
                        text_align="LEFT") as table:
            if header:
                r = table.row()
                for c in header:
                    r.cell(str(c))
            for row in rows:
                r = table.row()
                for c in row:
                    r.cell(str(c))
        self.set_y(self.get_y() + 2.5)

    def h3(self, title, x=None, w=None, gap=1.2):
        """Third-tier heading: charcoal Cond Bold, no rule. Below section() (H2)."""
        x = self.l_margin if x is None else x
        w = self.CW if w is None else w
        self.f("Cond", "B", 10, INK)
        self.set_xy(x, self.get_y())
        self.cell(w, lh_for(10), title, new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + gap)

    def rule(self, y, color=BRAND, width=1.0):
        self.set_draw_color(*color)
        self.set_line_width(width)
        self.line(self.l_margin, y, self.l_margin + self.CW, y)

    def rtext(self, y, s, size, family="Roboto", style="", color=INK, link=None):
        """Right-aligned single line, baseline-ish at y."""
        self.f(family, style, size, color)
        w = self.get_string_width(s)
        x = self.l_margin + self.CW - w
        self.text(x, y, s)
        if link:
            h = lh_for(size)
            self.link(x, y - h * 0.8, w, h, link=link)

    def accent_box(self, blocks, x, w, pad=3.2, gap=3.0, red_bar=True,
                   outline=False):
        """blocks: list of (text, family, style, size, color). Measures, draws
        white fill + accent, then renders. Returns nothing (advances y)."""
        inner = w - 2 * pad - (1.6 if red_bar else 0)
        tx = x + pad + (1.6 if red_bar else 0)
        total = 0
        heights = []
        for (t, fam, st, sz, col) in blocks:
            h = self.measure(t, inner, sz, fam, st)
            heights.append(h)
            total += h
        boxh = total + 2 * pad
        y = self.get_y()
        self.set_fill_color(*WHITE)
        if outline:
            self.set_draw_color(*PERI)
            self.set_line_width(0.35)
            self.rect(x, y, w, boxh, style="DF")
        else:
            self.rect(x, y, w, boxh, style="F")
        if red_bar:
            self.set_fill_color(*RED)
            self.rect(x, y, 1.6, boxh, style="F")
        cy = y + pad
        for (t, fam, st, sz, col), h in zip(blocks, heights):
            self.f(fam, st, sz, col)
            self.set_xy(tx, cy)
            self.multi_cell(inner, lh_for(sz), t, markdown=True, align="L",
                            new_x=XPos.LEFT, new_y=YPos.NEXT)
            cy += h
        self.set_y(y + boxh + gap)

    # ---- page composition -------------------------------------------------
    def masthead(self, label, label_link=None, wordmark_link=DGG_URL):
        y = self.get_y()
        self.f("CondBlack", "", 19, DARK)
        wordmark = "DIGITAL GROUND GAME"
        self.text(self.l_margin, y + 6.4, wordmark)
        ww = self.get_string_width(wordmark)
        wh = lh_for(19)
        self.link(self.l_margin, y + 6.4 - wh * 0.8, ww, wh, link=wordmark_link)
        self.rtext(y + 5.6, label.upper(), 8.5, "Cond", "B", MUTED, link=label_link)
        ry = y + 8.4
        self.rule(ry, BRAND, 1.1)
        self.set_y(ry + 2.2)

    # ---- block IR renderer ------------------------------------------------
    # The normalized content model shared by every document type and every
    # source-format ingester. A block is a (kind, payload) pair:
    #   ("h1"|"h2"|"h3", "Heading text")
    #   ("p", "Body text with **bold** and [links](url).")
    #   ("ul"|"ol", ["item", "item", ...])
    #   ("callout", "Red-bar highlight line.")
    #   ("note", "Outlined aside.")
    #   ("table", {"header": ["A", "B"], "rows": [["1", "2"], ...]})
    #   ("img", {"data": bytes})  or  {"path": "file.png"}
    # Inline markdown (**bold**, [text](url)) is passed through to fpdf2. Note a
    # literal "--" or "**" in payload text is eaten as a formatting marker (see
    # STYLEGUIDE.md); ingesters should escape or normalize those.
    def render_blocks(self, blocks, x=None, w=None):
        x = self.l_margin if x is None else x
        w = self.CW if w is None else w

        def safe(kind, p):
            if kind == "img":
                return p
            if isinstance(p, str):
                return pdf_safe(p)
            if isinstance(p, list):
                return [pdf_safe(i) for i in p]
            return {"header": [pdf_safe(c) for c in (p.get("header") or [])],
                    "rows": [[pdf_safe(c) for c in r]
                             for r in p.get("rows", [])]}

        blocks = [(kind, safe(kind, payload)) for kind, payload in blocks]
        for i, (kind, payload) in enumerate(blocks):
            # Headings render plain (cell, no markdown), so inline markers an
            # ingester added (e.g. a bold heading run in a .docx) must go.
            if kind == "h1":
                if i:
                    self.set_y(self.get_y() + 2.5)
                self.ensure_space(18)
                self.h1(plain_text(payload), x, w)
            elif kind == "h2":
                self.set_y(self.get_y() + 1.0)
                self.ensure_space(16)
                self.section(plain_text(payload), x, w)
            elif kind == "h3":
                self.set_y(self.get_y() + 0.6)
                self.ensure_space(14)
                self.h3(plain_text(payload), x, w)
            elif kind == "table":
                self.block_table(payload.get("header"),
                                 payload.get("rows", []), x, w)
            elif kind == "img":
                self.image_block(payload, x, w)
            elif kind == "p":
                self.para(payload, x, w, 10, INK, gap=2.2)
            elif kind == "ul":
                self.bullets(payload, x, w, 9.5)
                self.set_y(self.get_y() + 1.2)
            elif kind == "ol":
                self.bullets(payload, x, w, 9.5, numbered=True)
                self.set_y(self.get_y() + 1.2)
            elif kind == "callout":
                self.accent_box([(payload, "Roboto", "B", 10, INK)], x, w, gap=3.0)
            elif kind == "note":
                self.accent_box([(payload, "Roboto", "", 9.5, INK)], x, w,
                                red_bar=False, outline=True, gap=3.0)
            else:
                raise ValueError(f"Unknown block kind: {kind!r}")

    def image_block(self, payload, x=None, w=None, gap=3.0):
        """Render an ("img", {"data": bytes} or {"path": str}) block: centered,
        natural size at 96dpi capped to the column width and to most of a page.
        Unreadable image data is skipped rather than fatal."""
        import io
        x = self.l_margin if x is None else x
        w = self.CW if w is None else w
        data = payload.get("data")
        src = io.BytesIO(data) if data is not None else payload.get("path")
        if src is None:
            return
        try:
            from PIL import Image as PILImage
            with PILImage.open(io.BytesIO(data) if data is not None
                               else src) as im:
                iw, ih = im.size
        except Exception:
            return
        disp_w = min(w, iw * 25.4 / 96)
        disp_h = disp_w * ih / iw
        max_h = self.h - self.t_margin - self.b_margin - 20
        if disp_h > max_h:
            disp_w, disp_h = disp_w * max_h / disp_h, max_h
        self.ensure_space(min(disp_h + gap, max_h))
        try:
            self.image(src, x=x + (w - disp_w) / 2, y=self.get_y(),
                       w=disp_w, h=disp_h)
        except Exception:
            return
        self.set_y(self.get_y() + disp_h + gap)

    def col_pair(self, left_fn, right_fn, gap=8.0):
        colw = (self.CW - gap) / 2
        xL = self.l_margin
        xR = self.l_margin + colw + gap
        y0 = self.get_y()
        left_fn(xL, colw)
        yL = self.get_y()
        self.set_y(y0)
        right_fn(xR, colw)
        yR = self.get_y()
        self.set_y(max(yL, yR))
