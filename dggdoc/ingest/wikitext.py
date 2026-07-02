#!/usr/bin/env python3
"""MediaWiki wikitext -> block IR (stdlib only).

Parses the subset dggdoc.wiki.blocks_to_wikitext emits, plus common
hand-authored wikitext, so wiki pages round-trip into branded PDFs.
Templates, refs, comments, magic words, and Category/File links are
dropped; internal [[links]] keep their visible text only (no resolvable
URL in a PDF).
"""
import re

from .common import esc, clean

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_NOWIKI = re.compile(r"<nowiki>(.*?)</nowiki>", re.S | re.I)
_NOWIKI1 = re.compile(r"<nowiki\s*/?>", re.I)
_REF = re.compile(r"<ref\b[^>]*/>|<ref\b[^>]*>.*?</ref>", re.S | re.I)
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_MAGIC = re.compile(r"__[A-Z]+__")
_CATFILE = re.compile(
    r"\[\[\s*(?:Category|File|Image)\s*:(?:[^][]|\[\[[^][]*\]\])*\]\]", re.I)
_CALLOUT = re.compile(r'<div\b[^>]*class="dgg-callout"[^>]*>(.*?)</div>',
                      re.S | re.I)
_NOTE = re.compile(r'<div\b[^>]*class="dgg-note"[^>]*>(.*?)</div>',
                   re.S | re.I)
_QUOTE = re.compile(r"<blockquote\b[^>]*>(.*?)</blockquote>", re.S | re.I)
_DIV = re.compile(r"</?div\b[^>]*>", re.I)
_BR = re.compile(r"<br\s*/?>", re.I)
_HEADING = re.compile(r"(=+)\s*(.*?)\s*=+\s*$")
_RULE = re.compile(r"-{4,}\s*$")
# greedy inner: the exporter nests quotes when the subtitle carries markup;
# [^'] first keeps a lone '''bold''' line from matching
_SUBTITLE = re.compile(r"''([^'].*)''")
_LIST = re.compile(r"[*#]+")
_PLACE = re.compile(r"\x02(\d+)\x02")

_INLINE = re.compile(r"""
    \[\[([^][|]+)\|([^][]*)\]\]                        # internal link, piped
  | \[\[([^][]+)\]\]                                   # internal link
  | \[((?:https?|ftp)://[^\s\]]+)(?:\s+([^\]]+))?\]    # external link
  | '''''(.+?)'''''
  | '''(.+?)'''
  | ''(.+?)''
  | <u>(.*?)</u>
  | <(?:s|del|strike)>(.*?)</(?:s|del|strike)>
  | <(?:code|tt)>(.*?)</(?:code|tt)>
""", re.X | re.I)


def blocks_from_wikitext(text):
    # nowiki spans are stashed esc'd and restored after inline parsing so
    # their markup stays literal; \x01/\x02 sentinels cannot occur in text.
    stash = []

    def keep(m):
        stash.append(esc(m.group(1)))
        return "\x02%d\x02" % (len(stash) - 1)

    t = _COMMENT.sub("", text)
    t = _NOWIKI.sub(keep, t)
    t = _NOWIKI1.sub("", t)
    t = _REF.sub("", t)
    for _ in range(5):  # innermost-out; covers one level of nesting and more
        t, n = _TEMPLATE.subn("", t)
        if not n:
            break
    t = _MAGIC.sub("", t)
    t = _CATFILE.sub("", t)
    t = _CALLOUT.sub(lambda m: "\n\x01C" + m.group(1).replace("\n", " ") + "\n", t)
    t = _NOTE.sub(lambda m: "\n\x01N" + m.group(1).replace("\n", " ") + "\n", t)
    t = _QUOTE.sub(lambda m: "\n\x01N" + m.group(1).replace("\n", " ") + "\n", t)
    t = _DIV.sub("", t)  # remaining divs are transparent
    t = _BR.sub(" ", t)

    def inline(s):
        out, pos = [], 0
        for m in _INLINE.finditer(s):
            out.append(esc(s[pos:m.start()]))
            out.append(_marker(m, inline))
            pos = m.end()
        out.append(esc(s[pos:]))
        return "".join(out)

    def finish(raw):
        s = clean(inline(raw))
        return _PLACE.sub(lambda m: stash[int(m.group(1))], s)

    lines = t.split("\n")
    meta = {}

    # our exporter emits meta subtitle as a lone ''italic'' line + blank line
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines):
        m = _SUBTITLE.fullmatch(lines[i].strip())
        if m and (i + 1 >= len(lines) or not lines[i + 1].strip()):
            meta["subtitle"] = finish(m.group(1))
            i += 1
    lines = lines[i:]

    blocks, para = [], []
    lst = None  # open list block: (kind, items)

    def flush_para():
        if para:
            txt = finish(" ".join(para))
            if txt:
                blocks.append(("p", txt))
            para.clear()

    def flush_list():
        nonlocal lst
        if lst:
            blocks.append(lst)
            lst = None

    def flush():
        flush_para()
        flush_list()

    def add_item(kind, item):
        nonlocal lst
        if not lst or lst[0] != kind:
            flush()
            lst = (kind, [])
        if item:
            lst[1].append(item)

    def cell(c):
        # "attrs | text" cell prefix: attribute-ish (has =, no link bracket)
        if "|" in c:
            before, after = c.split("|", 1)
            if "=" in before and "[" not in before:
                c = after
        return finish(c)

    def parse_table(tlines):
        caption, header, rows = None, None, []
        cells, is_head = [], False

        def end_row():
            nonlocal header, cells, is_head
            if cells:
                if is_head and header is None:
                    header = cells
                else:
                    rows.append(cells)
            cells, is_head = [], False

        for raw in tlines:
            s = raw.strip()
            if s.startswith("|+"):
                caption = finish(s[2:])
            elif s.startswith("|-"):
                end_row()
            elif s.startswith("!"):
                if not cells:
                    is_head = True
                cells += [cell(c) for c in s[1:].split("!!")]
            elif s.startswith("|"):
                cells += [cell(c) for c in s[1:].split("||")]
            elif s and cells:  # multi-line cell continuation
                cells[-1] = clean(cells[-1] + " " + finish(s))
        end_row()
        return caption, {"header": header or [], "rows": rows}

    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        i += 1
        if not s:
            flush()
        elif s.startswith("\x01C"):
            flush()
            blocks.append(("callout", finish(s[2:])))
        elif s.startswith("\x01N"):
            flush()
            blocks.append(("note", finish(s[2:])))
        elif s.startswith("{|"):
            flush()
            depth, tlines = 1, []
            while i < n:
                r = lines[i].strip()
                i += 1
                if r.startswith("{|"):
                    depth += 1
                elif r.startswith("|}"):
                    depth -= 1
                    if not depth:
                        break
                tlines.append(r)
            caption, tbl = parse_table(tlines)
            if caption:
                blocks.append(("p", caption))
            blocks.append(("table", tbl))
        elif s[0] == "=" and _HEADING.fullmatch(s):
            flush()
            m = _HEADING.fullmatch(s)
            lvl = len(m.group(1))  # = and == both mean top-level section
            kind = "h1" if lvl <= 2 else "h2" if lvl == 3 else "h3"
            blocks.append((kind, finish(m.group(2))))
        elif _RULE.fullmatch(s):
            flush()
        elif s[0] in "*#":  # nesting flattens: item text on its own line
            marks = _LIST.match(s).group(0)
            add_item("ul" if marks[0] == "*" else "ol", finish(s[len(marks):]))
        elif s[0] == ";":
            parts = re.split(r":(?!//)", s[1:], maxsplit=1)
            term = finish(parts[0])
            item = "**" + term + "**" if term else ""
            if len(parts) > 1:
                item = clean(item + " " + finish(parts[1]))
            add_item("ul", item)
        elif s[0] == ":":
            body = s.lstrip(":").strip()
            if lst and lst[0] == "ul":
                add_item("ul", finish(body))
            elif body:
                flush_list()
                para.append(body)
        else:
            flush_list()
            para.append(s)
    flush()
    return meta, blocks


def _marker(m, inline):
    """Map one _INLINE match to fpdf2 markers (groups follow pattern order)."""
    page, plabel, page2, url, ulabel, bi, b, it, un, st, code = m.groups()
    if page is not None:
        return inline(plabel) if plabel else esc(page)
    if page2 is not None:
        return esc(page2)
    if url is not None:
        return "[" + (inline(ulabel) if ulabel else esc(url)) + "](" + url + ")"
    if bi is not None:
        return "**__" + inline(bi) + "__**"
    if b is not None:
        return "**" + inline(b) + "**"
    if it is not None:
        return "__" + inline(it) + "__"
    if un is not None:
        return "--" + inline(un) + "--"
    if st is not None:
        return "~~" + inline(st) + "~~"
    return inline(code)
