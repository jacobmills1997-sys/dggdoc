#!/usr/bin/env python3
"""groff/troff (man and ms macro packages) -> block IR (stdlib)."""
import re

from .common import esc, clean

# Named glyphs we translate; every other \(xx / \[xx] is stripped, never leaked.
_GLYPHS = {"em": " - ", "en": "-", "bu": "", "lq": '"', "rq": '"',
           "oq": "'", "cq": "'", "aq": "'", "dq": '"', "ga": "'",
           "hy": "-", "mi": "-", "co": "(c)", "rg": "(R)", "tm": "(TM)"}
# Single-char escapes; unknown ones print their char (groff's own behavior).
_ONE = {"-": "-", "&": "", "e": "\\", "~": " ", "0": " ", " ": " ",
        "|": "", "^": "", "%": "", "c": "", "t": " "}

_FONT_RE = re.compile(r"\\f(?:\((..)|\[([^\]]*)\]|(.))")
_ESC_RE = re.compile(
    r"\\s[+-]?\d+"                    # point-size change: drop
    r"|\\\*(?:\(..|\[[^\]]*\]|.)"     # string interpolation: drop
    r"|\\\((..)"                      # \(xx named glyph
    r"|\\\[([^\]]*)\]"                # \[name] named glyph
    r"|\\(.)")                        # \x single-char escape
_ARG_RE = re.compile(r'"([^"]*)"|(\S+)')
_COMMENT_RE = re.compile(r'\\".*')

_ONE_FONT = {"B": "**", "I": "__", "SB": "**", "SM": ""}
_ALT_FONT = {"BI": ("**", "__"), "IB": ("__", "**"), "BR": ("**", ""),
             "RB": ("", "**"), "IR": ("__", ""), "RI": ("", "__")}
_BULLETS = ("", "-", "*", "o", "•", "·")


def _esc_sub(m):
    two, name, one = m.group(1), m.group(2), m.group(3)
    if one is not None:
        return _ONE.get(one, one)
    if two is not None or name is not None:
        return _GLYPHS.get(two or name or "", "")
    return ""


def _chars(s):
    # esc() runs AFTER escape expansion so generated "--" etc. is neutralized.
    return esc(_ESC_RE.sub(_esc_sub, s))


def _wrap(mk, txt):
    """Wrap txt in a marker pair, keeping surrounding whitespace outside."""
    core = txt.strip()
    if not mk or not core:
        return txt
    head = txt[:len(txt) - len(txt.lstrip())]
    tail = txt[len(txt.rstrip()):]
    return head + mk + core + mk + tail


def _inline(s):
    """Expand \\f fonts to markers and character escapes to plain text."""
    s = re.sub(r"\\$", "", s)  # line-continuation backslash
    out, pos, cur, prev = [], 0, "R", "R"

    def emit(raw, font):
        txt = _chars(raw)
        if txt:
            out.append(_wrap(_ONE_FONT.get(font, ""), txt))

    for m in _FONT_RE.finditer(s):
        emit(s[pos:m.start()], cur)
        f = m.group(1) or m.group(2) or m.group(3) or "R"
        new = prev if f == "P" else "B" if "B" in f else "I" if "I" in f else "R"
        prev, cur, pos = cur, new, m.end()
    emit(s[pos:], cur)
    return "".join(out)


def _split_args(rest):
    return [a or b for a, b in _ARG_RE.findall(rest)]


def _table(raw_lines):
    tab, k = "\t", 0
    if raw_lines and raw_lines[0].rstrip().endswith(";"):
        m = re.search(r"tab\s*\((.)\)", raw_lines[0])
        if m:
            tab = m.group(1)
        k = 1
    while k < len(raw_lines):  # format section ends at a line ending in '.'
        line = raw_lines[k].rstrip()
        k += 1
        if line.endswith("."):
            break
    rows, in_fmt = [], False
    for line in raw_lines[k:]:
        s = line.strip()
        if in_fmt:  # .T& re-opens a format section
            in_fmt = not s.endswith(".")
            continue
        if not s or s in ("_", "="):
            continue
        if s.startswith("."):
            in_fmt = s.startswith(".T&") and not s.endswith(".")
            continue
        rows.append([clean(_inline(c)) for c in line.split(tab)])
    if not rows:
        return None
    return {"header": rows[0], "rows": rows[1:]}


def blocks_from_groff(text):
    meta, blocks = {}, []
    para, items = [], []
    cur_item = None       # None = not in a list item; list = accumulating one
    tp_pending = False    # next text line is a .TP tag
    collect, cbuf = None, []  # multi-line collector: title/author/hN/note

    def flush_para():
        nonlocal para
        txt = clean(" ".join(para))
        if txt:
            blocks.append(("p", txt))
        para = []

    def end_item():
        nonlocal cur_item
        if cur_item is not None:
            txt = clean(" ".join(cur_item))
            if txt:
                items.append(txt)
            cur_item = None

    def flush_list():
        nonlocal items
        end_item()
        if items:
            blocks.append(("ul", items))
            items = []

    def flush_all():
        flush_para()
        flush_list()

    def end_collect():
        nonlocal collect, cbuf
        txt = clean(" ".join(cbuf))
        if txt:
            if collect == "title":
                meta.setdefault("title", txt)
            elif collect == "author":
                meta.setdefault("author", txt)
            else:  # h1/h2/h3/note
                blocks.append((collect, txt))
        collect, cbuf = None, []

    def add_text(s):
        nonlocal cur_item, tp_pending
        if not s:
            return
        if collect is not None:
            cbuf.append(s)
        elif tp_pending:
            end_item()
            # Tag lines that already carry font markers keep them as-is.
            styled = "**" in s or "__" in s
            cur_item = [s if styled else _wrap("**", s)]
            tp_pending = False
        elif cur_item is not None:
            cur_item.append(s)
        else:
            para.append(s)

    lines = text.splitlines()
    i, n = 0, len(lines)
    while i < n:
        raw = lines[i]
        i += 1

        if not raw.startswith((".", "'")):
            line = _COMMENT_RE.sub("", raw)
            if line.strip():
                add_text(clean(_inline(line)))
            elif collect is not None:
                end_collect()
            else:
                flush_all()
            continue

        body = _COMMENT_RE.sub("", raw[1:]).strip()
        if not body:  # comment or bare control char
            continue
        parts = body.split(None, 1)
        name, rest = parts[0], parts[1] if len(parts) > 1 else ""
        if collect is not None:
            end_collect()

        if name == "TH":  # man page header (title arg only)
            a = _split_args(rest)
            if a:
                meta.setdefault("title", clean(_inline(a[0])))
            flush_all()
        elif name == "TL":
            flush_all()
            collect = "title"
        elif name == "AU":
            flush_all()
            collect = "author"
        elif name in ("ND", "DA"):
            if rest:
                meta.setdefault("date", clean(_inline(rest)))
        elif name in ("SH", "SS"):
            flush_all()
            kind = "h1" if name == "SH" else "h2"
            a = _split_args(rest)
            if a:
                blocks.append((kind, clean(_inline(" ".join(a)))))
            else:  # ms style: heading text on the following line(s)
                collect = kind
        elif name == "NH":
            flush_all()
            m = re.match(r"\d+", rest)
            lvl = int(m.group()) if m else 1
            collect = "h1" if lvl <= 1 else "h2" if lvl == 2 else "h3"
        elif name in ("PP", "LP", "P", "sp"):
            flush_all()
        elif name == "IP":
            flush_para()
            end_item()
            a = _split_args(rest)
            tag = clean(_inline(a[0])) if a else ""
            cur_item = [] if tag in _BULLETS else [tag]
        elif name == "TP":
            flush_para()
            end_item()
            tp_pending = True
        elif name == "QP":
            flush_all()
            collect = "note"
        elif name == "QS":
            flush_all()
            buf = []
            while i < n:
                nxt = lines[i]
                i += 1
                if re.match(r"[.']\s*QE\b", nxt):
                    break
                if not nxt.startswith((".", "'")):
                    buf.append(_inline(nxt))
            txt = clean(" ".join(buf))
            if txt:
                blocks.append(("note", txt))
        elif name == "nf":
            flush_all()
            buf = []
            while i < n:
                nxt = lines[i]
                i += 1
                if re.match(r"[.']\s*fi\b", nxt):
                    break
                if not nxt.startswith((".", "'")):
                    buf.append(_inline(nxt))
            txt = "\n".join(buf).rstrip()
            if txt:
                blocks.append(("note", txt))
        elif name == "TS":
            flush_all()
            buf = []
            while i < n:
                nxt = lines[i]
                i += 1
                if re.match(r"[.']\s*TE\b", nxt):
                    break
                buf.append(nxt)
            tbl = _table(buf)
            if tbl:
                blocks.append(("table", tbl))
        elif name in ("de", "ig"):  # skip definition/ignore body to ".."
            while i < n and lines[i].strip() != "..":
                i += 1
            i += 1
        elif name in _ONE_FONT:
            txt = clean(_inline(" ".join(_split_args(rest))))
            if txt:
                add_text(_wrap(_ONE_FONT[name], txt))
        elif name in _ALT_FONT:
            marks = _ALT_FONT[name]
            out = []
            for j, arg in enumerate(_split_args(rest)):
                t = _inline(arg)
                if t:
                    out.append(_wrap(marks[j % 2], t))
            txt = clean("".join(out))  # alternating args join with no space
            if txt:
                add_text(txt)
        # .br, .RS/.RE, and anything unrecognized: drop the macro line.

    if collect is not None:
        end_collect()
    flush_all()
    return meta, blocks
