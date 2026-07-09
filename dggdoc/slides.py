#!/usr/bin/env python3
"""
Digital Ground Game -- Google Slides / PowerPoint THEME.

Builds a real theme, not just a deck of example slides: it restyles the slide
master's built-in layouts on-brand and sets the theme font + color scheme, so
after import the layouts are selectable (Slide > Apply layout) and the theme
carries the DGG palette and Roboto / Roboto Condensed fonts.

    write_theme(out_path)              starter deck + selectable DGG layouts
    blocks_to_pptx(meta, blocks, out)  auto-deck from the shared block IR

Import into Google Slides:
    1. Upload the .pptx to Google Drive; open it with Google Slides.
    2. File > Save as Google Slides.
    3. New slide > pick a layout (DGG Title, DGG Section, DGG Content, ...), or
       Slide > Apply layout to restyle an existing one. Slide > Edit theme shows
       the master and layouts; reuse them in another deck via File > Import
       slides.

Styled layouts: DGG Title, DGG Section (brand-blue), DGG Content (masthead +
title + bullets), DGG Two Content, DGG Title Only, DGG Closing (brand-blue),
DGG Blank. Fonts are native Google Fonts, so they resolve on import.

The bundled DGG mark (assets/) carries the brand across the deck: the title
layout features it as the hero (in place of the text masthead), and every other
layout gets it as a faint bottom-right watermark -- blue on light layouts, white
on the brand-blue ones. Because it lives on the layouts, every slide (starter,
auto-built, or hand-made) inherits it.

NOTE: verified structurally and via a LibreOffice preview here; final
confirmation that Google Slides surfaces the layouts as selectable must be done
by importing the file (that cannot be tested from this environment).
"""
import os
import re
import struct

from .brand import (ensure_package, BRAND, DARK, RED, INK, PAPER, PERI, MUTED,
                    WHITE)

ensure_package("pptx", "python-pptx")
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn, nsdecls
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree

HEAD = "Roboto Condensed"
BODY = "Roboto"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"

# Bundled DGG mark (see assets/build_logo_pngs.py for how the PNGs derive from
# the SVG). Opaque rasters; watermark opacity is applied per-use in the XML.
_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
LOGO_BLUE = os.path.join(_ASSETS, "dgg_logo_blue.png")    # DARK ink, opaque
LOGO_WHITE = os.path.join(_ASSETS, "dgg_logo_white.png")  # white ink, opaque

# Built-in layout indices in the default python-pptx template.
# L_CLOSING is 'Content with Caption' (title + horizontal body); NOT layout 9,
# whose body is a vertical-text placeholder.
L_TITLE, L_CONTENT, L_SECTION, L_TWO, L_TITLE_ONLY, L_BLANK, L_CLOSING = \
    0, 1, 2, 3, 5, 6, 7

_ID = [100]


def rgb(t):
    return RGBColor(*t)


def hexv(t):
    return "%02X%02X%02X" % t


def _xesc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _next_id():
    _ID[0] += 1
    return _ID[0]


def _png_aspect(path):
    """Width/height of a PNG from its IHDR, without pulling in Pillow."""
    with open(path, "rb") as f:
        w, h = struct.unpack(">II", f.read(24)[16:24])
    return w / h


# ==========================================================================
# Decoration -- raw-XML shapes appended to a LAYOUT's shape tree. (The high-level
# add_textbox/add_shape API is slide-only; layouts need XML.) Layout shapes show
# on every slide created from that layout, which is what makes them theme decor.
# ==========================================================================
def deco_rect(layout, x, y, w, h, color):
    xml = (
        '<p:sp %s>'
        '<p:nvSpPr><p:cNvPr id="%d" name="deco-rect"/><p:cNvSpPr/><p:nvPr/>'
        '</p:nvSpPr><p:spPr>'
        '<a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
        '<a:ln><a:noFill/></a:ln></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'
    ) % (nsdecls("p", "a"), _next_id(), int(Inches(x)), int(Inches(y)),
         int(Inches(w)), int(Inches(h)), hexv(color))
    layout.shapes._spTree.append(parse_xml(xml))


def deco_text(layout, x, y, w, h, text, size, color, font, bold=True, algn="l"):
    xml = (
        '<p:sp %s>'
        '<p:nvSpPr><p:cNvPr id="%d" name="deco-text"/><p:cNvSpPr txBox="1"/>'
        '<p:nvPr/></p:nvSpPr><p:spPr>'
        '<a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
        '<p:txBody>'
        '<a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0"/>'
        '<a:lstStyle/><a:p><a:pPr algn="%s"/>'
        '<a:r><a:rPr lang="en-US" sz="%d" b="%d">'
        '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
        '<a:latin typeface="%s"/></a:rPr><a:t>%s</a:t></a:r></a:p>'
        '</p:txBody></p:sp>'
    ) % (nsdecls("p", "a"), _next_id(), int(Inches(x)), int(Inches(y)),
         int(Inches(w)), int(Inches(h)), algn, int(size * 100),
         1 if bold else 0, hexv(color), font, _xesc(text))
    layout.shapes._spTree.append(parse_xml(xml))


def deco_picture(layout, x, y, w, image_path, alpha=None, to_back=False):
    """Embed an image as layout decoration, so it shows on every slide built
    from the layout. LayoutShapes has no add_picture, so relate the image part
    by hand and append a raw <p:pic>. `alpha` (0..100000) applies a:alphaModFix
    for a watermark; `to_back` drops it behind content."""
    h = w / _png_aspect(image_path)
    _, rId = layout.part.get_or_add_image_part(image_path)
    amod = ('<a:alphaModFix amt="%d"/>' % int(alpha)) if alpha is not None else ""
    xml = (
        '<p:pic %s>'
        '<p:nvPicPr><p:cNvPr id="%d" name="deco-logo"/>'
        '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>'
        '<p:nvPr/></p:nvPicPr>'
        '<p:blipFill><a:blip r:embed="%s">%s</a:blip>'
        '<a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        '</p:pic>'
    ) % (nsdecls("p", "a", "r"), _next_id(), rId, amod,
         int(Inches(x)), int(Inches(y)), int(Inches(w)), int(Inches(h)))
    spTree = layout.shapes._spTree
    if to_back:
        spTree.insert(2, parse_xml(xml))    # after nvGrpSpPr, grpSpPr -> back
    else:
        spTree.append(parse_xml(xml))


def watermark(layout, W, H, dark=False):
    """Faint DGG mark, bottom-right, behind content. White on brand-blue
    layouts, blue on light ones."""
    path = LOGO_WHITE if dark else LOGO_BLUE
    w = 1.7
    deco_picture(layout, W - 0.4 - w, H - 0.4 - w / _png_aspect(path), w, path,
                 alpha=42000 if dark else 22000, to_back=True)


def title_logo(layout, x, y=0.7, w=3.2):
    """Blue DGG mark as the title-slide hero (replaces the text masthead)."""
    deco_picture(layout, x, y, w, LOGO_BLUE)


def masthead(layout, W, M, dark=False):
    ink = WHITE if dark else DARK
    deco_text(layout, M, 0.42, 7.0, 0.4, "DIGITAL GROUND GAME", 12, ink, HEAD)
    deco_rect(layout, M, 0.92, W - 2 * M, 0.03, WHITE if dark else BRAND)


# ==========================================================================
# Placeholder + background styling (high-level API works on layouts here)
# ==========================================================================
def bg(container, color):
    container.background.fill.solid()
    container.background.fill.fore_color.rgb = rgb(color)


def move(ph, x, y, w, h):
    ph.left, ph.top, ph.width, ph.height = (Inches(x), Inches(y),
                                            Inches(w), Inches(h))


def style_ph(ph, font, size, color, bold=True, bullet=False, algn="l"):
    """Set the placeholder's level-1 list style (a:lstStyle/a:lvl1pPr/a:defRPr).
    This is what slide text actually inherits -- setting run font on the layout
    placeholder's paragraph does NOT propagate. Replaces any existing lstStyle."""
    txBody = ph.text_frame._txBody
    for ls in txBody.findall(qn("a:lstStyle")):
        txBody.remove(ls)
    if bullet:
        bu = ('<a:buClr><a:srgbClr val="%s"/></a:buClr>'
              '<a:buFont typeface="Arial"/><a:buChar char="•"/>' % hexv(BRAND))
        mar = ' marL="228600" indent="-228600"'
    else:
        bu = "<a:buNone/>"
        mar = ' marL="0" indent="0"'
    xml = (
        '<a:lstStyle %s><a:lvl1pPr%s algn="%s">%s'
        '<a:defRPr sz="%d" b="%d">'
        '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
        '<a:latin typeface="%s"/></a:defRPr>'
        '</a:lvl1pPr></a:lstStyle>'
    ) % (nsdecls("a"), mar, algn, bu, int(size * 100), 1 if bold else 0,
         hexv(color), font)
    txBody.find(qn("a:bodyPr")).addnext(parse_xml(xml))


# ==========================================================================
# Theme font + color scheme (XML edit; best-effort, wrapped so it never fatals)
# ==========================================================================
def style_theme(prs, name="Digital Ground Game"):
    sm = prs.slide_masters[0]
    try:
        tp = sm.part.part_related_by(RT.THEME)
    except KeyError:
        return
    root = etree.fromstring(tp.blob)
    ns = {"a": A_NS}
    root.set("name", name)
    for tag, face in (("majorFont", HEAD), ("minorFont", BODY)):
        latin = root.find(f".//a:{tag}/a:latin", ns)
        if latin is not None:
            latin.set("typeface", face)
    palette = {"dk1": INK, "lt1": WHITE, "dk2": DARK, "lt2": PAPER,
               "accent1": BRAND, "accent2": RED, "accent3": PERI,
               "accent4": MUTED, "accent5": DARK, "accent6": BRAND,
               "hlink": BRAND, "folHlink": DARK}
    scheme = root.find(".//a:clrScheme", ns)
    if scheme is not None:
        for child in scheme:
            tag = etree.QName(child).localname
            if tag in palette:
                for sub in list(child):
                    child.remove(sub)
                etree.SubElement(child, qn("a:srgbClr")).set(
                    "val", hexv(palette[tag]))
    tp._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                              standalone=True)


# ==========================================================================
# Layout styling
# ==========================================================================
def build_theme(prs):
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    W, H, M = 13.333, 7.5, 0.75
    sm = prs.slide_masters[0]
    bg(sm, PAPER)
    lays = sm.slide_layouts

    # ---- DGG Title ----
    t = lays[L_TITLE]
    t.name = "DGG Title"
    bg(t, PAPER)
    title_logo(t, M)          # hero DGG mark, top-left (no text masthead here)
    move(t.placeholders[0], M, 2.9, W - 2 * M, 1.4)
    style_ph(t.placeholders[0], HEAD, 30, INK)
    move(t.placeholders[1], M, 4.35, W - 2 * M, 1.0)
    style_ph(t.placeholders[1], BODY, 15, MUTED, bold=False)

    # ---- DGG Section (brand-blue divider) ----
    s = lays[L_SECTION]
    s.name = "DGG Section"
    bg(s, BRAND)
    move(s.placeholders[0], M, 2.9, W - 2 * M, 1.6)
    style_ph(s.placeholders[0], HEAD, 40, WHITE)
    deco_rect(s, M, 4.6, 3.2, 0.04, WHITE)
    move(s.placeholders[1], M, 4.85, W - 2 * M, 1.0)
    style_ph(s.placeholders[1], BODY, 15, PERI, bold=False)
    watermark(s, W, H, dark=True)

    # ---- DGG Content (masthead + title + bullets) ----
    c = lays[L_CONTENT]
    c.name = "DGG Content"
    bg(c, PAPER)
    masthead(c, W, M)
    deco_rect(c, M, 2.02, W - 2 * M, 0.012, PERI)
    move(c.placeholders[0], M, 1.3, W - 2 * M, 0.7)
    style_ph(c.placeholders[0], HEAD, 22, BRAND)
    move(c.placeholders[1], M, 2.25, W - 2 * M, 4.4)
    style_ph(c.placeholders[1], BODY, 15, INK, bold=False, bullet=True)
    watermark(c, W, H)

    # ---- DGG Two Content ----
    tw = lays[L_TWO]
    tw.name = "DGG Two Content"
    bg(tw, PAPER)
    masthead(tw, W, M)
    deco_rect(tw, M, 2.02, W - 2 * M, 0.012, PERI)
    move(tw.placeholders[0], M, 1.3, W - 2 * M, 0.7)
    style_ph(tw.placeholders[0], HEAD, 22, BRAND)
    half = (W - 2 * M) / 2 - 0.25
    for idx, x in ((1, M), (2, M + half + 0.5)):
        move(tw.placeholders[idx], x, 2.25, half, 4.4)
        style_ph(tw.placeholders[idx], BODY, 14, INK, bold=False, bullet=True)
    watermark(tw, W, H)

    # ---- DGG Title Only ----
    to = lays[L_TITLE_ONLY]
    to.name = "DGG Title Only"
    bg(to, PAPER)
    masthead(to, W, M)
    deco_rect(to, M, 2.02, W - 2 * M, 0.012, PERI)
    move(to.placeholders[0], M, 1.3, W - 2 * M, 0.7)
    style_ph(to.placeholders[0], HEAD, 22, BRAND)
    watermark(to, W, H)

    # ---- DGG Closing (brand-blue CTA) -- 'Content with Caption': ph0 title,
    # ph1 object (hidden offscreen), ph2 horizontal body.
    cl = lays[L_CLOSING]
    cl.name = "DGG Closing"
    bg(cl, BRAND)
    move(cl.placeholders[0], M, 2.6, W - 2 * M, 1.0)
    style_ph(cl.placeholders[0], HEAD, 30, WHITE)
    deco_rect(cl, M, 3.55, 3.2, 0.04, RED)
    watermark(cl, W, H, dark=True)
    move(cl.placeholders[1], -2, -2, 0.02, 0.02)          # hide object ph
    move(cl.placeholders[2], M, 3.95, W - 2 * M - 2, 1.4)
    style_ph(cl.placeholders[2], BODY, 16, WHITE, bold=False)

    # ---- DGG Blank ----
    b = lays[L_BLANK]
    b.name = "DGG Blank"
    bg(b, PAPER)
    watermark(b, W, H)

    style_theme(prs)
    return sm


# ==========================================================================
# Starter slides (deck opens with examples; each uses a styled layout)
# ==========================================================================
def add_starters(prs):
    lays = prs.slide_masters[0].slide_layouts

    def slide(idx):
        return prs.slides.add_slide(lays[idx])

    def fill(s, idx, text=None, bullets=None):
        ph = s.placeholders[idx]
        if bullets:
            tf = ph.text_frame
            tf.clear()
            for i, b in enumerate(bullets):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = b
        else:
            ph.text = text

    s = slide(L_TITLE)
    fill(s, 0, "Presentation title")
    fill(s, 1, "One-line subtitle: what this deck covers and for whom.")

    s = slide(L_SECTION)
    fill(s, 0, "Section divider")
    fill(s, 1, "01")

    s = slide(L_CONTENT)
    fill(s, 0, "Content slide title")
    fill(s, 1, bullets=[
        "One idea per bullet, one line if you can.",
        "Numbers beat assertions; cite the source.",
        "Three to five bullets per slide, then start another.",
    ])

    s = slide(L_TWO)
    fill(s, 0, "Two-column comparison")
    fill(s, 1, bullets=["Left column point.",
                        "Another left column point."])
    fill(s, 2, bullets=["Right column point.",
                        "Another right column point."])

    s = slide(L_CLOSING)
    fill(s, 0, "Closing call to action")
    fill(s, 2, "One sentence on the next step, and who to contact to take it.")


def write_theme(out_path):
    """Write the selectable-layout theme deck (with starter slides)."""
    prs = Presentation()
    build_theme(prs)
    add_starters(prs)
    prs.save(out_path)


# ==========================================================================
# Block IR -> deck (auto-populate the theme from ingested source)
# ==========================================================================
def _plain(s):
    """Strip fpdf2 markdown markers + escape ZWSP; slide runs are plain text."""
    s = (s or "").replace("​", "")
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    s = re.sub(r"~~(.+?)~~", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s.strip()


def _chunk(items, max_lines=11, width=90):
    """Split body items into slide-sized groups by estimated wrapped lines."""
    groups, cur, lines = [], [], 0
    for it in items:
        n = max(1, (len(it["text"]) + width - 1) // width)
        if cur and lines + n > max_lines:
            groups.append(cur)
            cur, lines = [], 0
        cur.append(it)
        lines += n
    if cur:
        groups.append(cur)
    return groups


def _set_body(ph, items):
    tf = ph.text_frame
    tf.clear()
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        for tag in ("a:buNone", "a:buChar", "a:buFont", "a:buClr"):
            for el in pPr.findall(qn(tag)):
                pPr.remove(el)
        if not it["bullet"]:
            etree.SubElement(pPr, qn("a:buNone"))
        r = p.add_run()
        r.text = it["text"]
        if it.get("bold"):
            r.font.bold = True


def _add_table(slide, header, rows, W=13.333, M=0.75):
    data = ([header] if header else []) + [r for r in rows]
    if not data:
        return
    ncol = max(len(r) for r in data)
    nrow = len(data)
    gf = slide.shapes.add_table(nrow, ncol, Inches(M), Inches(2.4),
                                Inches(W - 2 * M), Inches(0.42 * nrow))
    tbl = gf.table
    tbl.first_row = bool(header)
    for ri, row in enumerate(data):
        head = bool(header) and ri == 0
        for ci in range(ncol):
            cell = tbl.cell(ri, ci)
            cell.text = _plain(row[ci]) if ci < len(row) else ""
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(BRAND if head else WHITE)
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(11)
                p.font.name = BODY
                p.font.bold = head
                p.font.color.rgb = rgb(WHITE if head else INK)


def blocks_to_pptx(meta, blocks, out_path):
    """Build a themed deck from the shared block IR. h1 -> section divider;
    h2 -> content slide whose following p/ul/ol/h3/callout become its body
    (paginated when full); table -> its own slide."""
    prs = Presentation()
    build_theme(prs)
    lays = prs.slide_masters[0].slide_layouts

    def slide(idx):
        return prs.slides.add_slide(lays[idx])

    # title slide from metadata
    s = slide(L_TITLE)
    s.placeholders[0].text = _plain(meta.get("title", "Untitled"))
    subtitle = _plain(meta.get("subtitle", "")) or _plain(meta.get("author", ""))
    if subtitle:
        s.placeholders[1].text = subtitle

    state = {"title": None, "items": []}
    sec = [0]

    def flush():
        if not state["items"]:
            return
        groups = _chunk(state["items"])
        for i, g in enumerate(groups):
            title = state["title"] or "Overview"
            cs = slide(L_CONTENT)
            cs.placeholders[0].text = _plain(title + (" (cont.)" if i else ""))
            _set_body(cs.placeholders[1], g)
        state["items"] = []

    for kind, payload in blocks:
        if kind == "h1":
            flush()
            state["title"] = None
            sec[0] += 1
            ss = slide(L_SECTION)
            ss.placeholders[0].text = _plain(payload)
            ss.placeholders[1].text = f"{sec[0]:02d}"
        elif kind == "h2":
            flush()
            state["title"] = payload
        elif kind == "h3":
            state["items"].append({"text": _plain(payload), "bullet": False, "bold": True})
        elif kind == "p":
            state["items"].append({"text": _plain(payload), "bullet": False, "bold": False})
        elif kind == "ul":
            for it in payload:
                state["items"].append({"text": _plain(it), "bullet": True, "bold": False})
        elif kind == "ol":
            for i, it in enumerate(payload, 1):
                state["items"].append({"text": f"{i}. {_plain(it)}", "bullet": False, "bold": False})
        elif kind in ("callout", "note"):
            state["items"].append({"text": _plain(payload), "bullet": False, "bold": True})
        elif kind == "table":
            flush()
            ts = slide(L_TITLE_ONLY)
            ts.placeholders[0].text = _plain(state["title"] or "Table")
            _add_table(ts, payload.get("header"), payload.get("rows", []))
        elif kind == "img":
            flush()
            _add_picture(slide(L_TITLE_ONLY), state["title"], payload)
    flush()
    prs.save(out_path)


def _add_picture(ts, title, payload, W=13.333, M=0.75):
    """Image on its own Title Only slide, centered and fit below the title."""
    import io
    ts.placeholders[0].text = _plain(title or "Figure")
    data = payload.get("data")
    src = io.BytesIO(data) if data is not None else payload.get("path")
    if src is None:
        return
    try:
        pic = ts.shapes.add_picture(src, Inches(M), Inches(2.2),
                                    width=Inches(W - 2 * M))
    except Exception:
        return
    max_h = Inches(7.5 - 2.6)
    if pic.height > max_h:
        ratio = max_h / pic.height
        pic.width = int(pic.width * ratio)
        pic.height = max_h
    pic.left = int((Inches(W) - pic.width) / 2)
