#!/usr/bin/env python3
"""LaTeX -> block IR (pylatexenc)."""
from ..brand import ensure_package
from .common import esc, clean


def blocks_from_latex(text):
    ensure_package("pylatexenc", "pylatexenc")
    from pylatexenc.latexwalker import (
        LatexWalker, LatexCharsNode, LatexMacroNode, LatexGroupNode,
        LatexEnvironmentNode, LatexMathNode, LatexCommentNode,
        get_default_latex_context_db)
    from pylatexenc.macrospec import MacroSpec

    try:
        from pylatexenc.latexwalker import LatexSpecialsNode
    except ImportError:
        LatexSpecialsNode = ()

    SECTION = {"chapter": "h1", "section": "h1", "subsection": "h2",
               "subsubsection": "h3", "paragraph": "h3"}
    INLINE_WRAP = {"textbf": "**", "textit": "__", "emph": "__",
                   "underline": "--", "texttt": "", "textsc": ""}
    # Macros whose arguments must not leak into body text (preamble / layout).
    PREAMBLE_SKIP = {"documentclass", "usepackage", "pagestyle", "geometry",
                     "setlength", "hypersetup", "bibliographystyle", "input",
                     "include", "renewcommand", "newcommand", "definecolor"}
    meta = {}

    # Teach pylatexenc that href takes two args and url takes one, so links are
    # recognized (hyperref is not loaded, so these are absent from the default).
    ctx = get_default_latex_context_db()
    ctx.add_context_category("dgg-extra", prepend=True, macros=[
        MacroSpec("href", "{{"), MacroSpec("url", "{")])

    def args(node):
        argd = getattr(node, "nodeargd", None)
        if argd and getattr(argd, "argnlist", None):
            return [a for a in argd.argnlist if a is not None]
        return []

    def inline(nodes):
        out = []
        for n in nodes or []:
            if isinstance(n, LatexCharsNode):
                out.append(esc(n.chars))
            elif isinstance(n, LatexGroupNode):
                out.append(inline(n.nodelist))
            elif isinstance(n, LatexMathNode):
                out.append(esc(clean(n.latex_verbatim().strip("$"))))
            elif LatexSpecialsNode and isinstance(n, LatexSpecialsNode):
                s = n.specials_chars
                out.append(" " if s == "~" else "-" if set(s) == {"-"} else esc(s))
            elif isinstance(n, LatexMacroNode):
                name = n.macroname
                a = args(n)
                if name in INLINE_WRAP:
                    mk = INLINE_WRAP[name]
                    out.append(mk + inline(a[-1:]) + mk if a else "")
                elif name == "href" and len(a) >= 2:
                    out.append(f"[{inline(a[1:2])}]({inline(a[0:1])})")
                elif name == "url" and a:
                    u = inline(a[:1])
                    out.append(f"[{u}]({u})")
                elif name in ("\\", "newline", "par"):
                    out.append(" ")
                elif name in ("today",):
                    out.append("")
                else:
                    out.append(inline(a[-1:]) if a else "")
        return "".join(out)

    blocks = []
    buf = []

    def flush():
        txt = clean("".join(buf))
        buf.clear()
        for chunk in txt.split("￿"):  # paragraph separator marker
            chunk = clean(chunk)
            if chunk:
                blocks.append(("p", chunk))

    def walk(nodes):
        for n in nodes or []:
            if isinstance(n, LatexCommentNode):
                continue
            if isinstance(n, LatexCharsNode):
                # blank line (>=2 newlines) => paragraph break
                buf.append(n.chars.replace("\n\n", "￿"))
            elif isinstance(n, LatexGroupNode):
                walk(n.nodelist)
            elif isinstance(n, LatexEnvironmentNode):
                env = n.environmentname
                if env == "document":
                    walk(n.nodelist)
                elif env in ("itemize", "enumerate"):
                    flush()
                    blocks.append(("ul" if env == "itemize" else "ol",
                                   _latex_items(n.nodelist, inline)))
                elif env in ("abstract", "quote", "quotation"):
                    flush()
                    blocks.append(("note", clean(inline(n.nodelist))))
                elif env in ("tabular", "tabular*", "array"):
                    flush()
                    blocks.append(_latex_table_block(n.nodelist))
                else:  # table/figure/center floats and unknown envs: recurse
                    walk(n.nodelist)
            elif isinstance(n, LatexMacroNode):
                name = n.macroname
                if name in SECTION:
                    flush()
                    a = args(n)
                    blocks.append((SECTION[name], clean(inline(a[-1:]))))
                elif name == "title" and args(n):
                    meta["title"] = clean(inline(args(n)[-1:]))
                elif name == "author" and args(n):
                    meta["author"] = clean(inline(args(n)[-1:]))
                elif name == "date" and args(n):
                    meta["date"] = clean(inline(args(n)[-1:]))
                elif name in PREAMBLE_SKIP or name in (
                        "maketitle", "tableofcontents", "newpage", "clearpage",
                        "bigskip", "medskip", "smallskip", "noindent",
                        "centering", "caption", "label", "hline", "toprule",
                        "midrule", "bottomrule"):
                    continue
                else:
                    buf.append(inline([n]))
            elif isinstance(n, LatexMathNode):
                buf.append(inline([n]))

    nodes = LatexWalker(text, latex_context=ctx).get_latex_nodes()[0]
    # Capture title/author/date from the preamble, then render only the document
    # body if there is one (skips documentclass/usepackage/etc. entirely).
    for n in nodes:
        if isinstance(n, LatexMacroNode) and n.macroname in ("title", "author", "date"):
            a = args(n)
            if a:
                meta[n.macroname] = clean(inline(a[-1:]))
    doc_env = next((n for n in nodes if isinstance(n, LatexEnvironmentNode)
                    and n.environmentname == "document"), None)
    walk(doc_env.nodelist if doc_env else nodes)
    flush()
    return meta, blocks


def _latex_items(nodes, inline):
    """Split an itemize/enumerate nodelist on \\item into cleaned strings."""
    from pylatexenc.latexwalker import LatexMacroNode
    items, cur = [], []

    def push():
        txt = clean(inline(cur))
        if txt:
            items.append(txt)
        cur.clear()

    for n in nodes:
        if isinstance(n, LatexMacroNode) and n.macroname == "item":
            push()
        else:
            cur.append(n)
    push()
    return items


def _latex_table_block(nodes):
    """Parse a tabular body (nodelist) into a ('table', {...}) block. Rows split
    on \\\\, columns on &; cells flattened to plain text (inline styling in cells
    is dropped). First row is treated as the header."""
    from pylatexenc.latex2text import LatexNodes2Text
    to_text = LatexNodes2Text()
    src = "".join(n.latex_verbatim() for n in nodes)
    for macro in (r"\hline", r"\toprule", r"\midrule", r"\bottomrule"):
        src = src.replace(macro, "")
    rows = []
    for line in src.split(r"\\"):
        if not line.strip():
            continue
        cells = [clean(to_text.latex_to_text(c)) for c in line.split("&")]
        rows.append(cells)
    if not rows:
        return ("p", "")
    return ("table", {"header": rows[0], "rows": rows[1:]})
