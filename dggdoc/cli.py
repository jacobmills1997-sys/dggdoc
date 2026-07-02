#!/usr/bin/env python3
"""
Digital Ground Game -- command line interface.

    dggdoc ingest INPUT [--template report|memo|brief|pitch|onepager|slides|wikitext]
                        [--title T] [--subtitle S] [--author A] [--date D]
                        [--label L] [--out PATH]
    dggdoc slides   [--out PATH]     write the selectable-layout theme .pptx
    dggdoc wiki-css [--out PATH]     write MediaWiki:Common.css for the org wiki

`dggdoc INPUT ...` (a bare source file) is shorthand for `dggdoc ingest`.
Outputs default to ./out/ under the current directory.
"""
import argparse
import os
import re
import sys

from .brand import plain_text, safe_name


def _is_byline(s):
    """True for a short list of names ('A. Person, B. Person, Et al' or
    'By Someone') -- no sentence punctuation, mostly capitalized words."""
    s = s.rstrip(".")
    if not s or len(s) > 110 or re.search(r"[.!?:;]", s):
        return False
    if not (s.lower().startswith("by ") or "," in s):
        return False
    words = [w for w in re.split(r"[\s,]+", s) if w]
    caps = sum(1 for w in words if w[:1].isupper())
    return len(words) <= 14 and caps >= max(2, len(words) // 2)
from .render import build_doc, EXT, TEMPLATES


def _out_dir():
    d = os.path.join(os.getcwd(), "out")
    os.makedirs(d, exist_ok=True)
    return d


def _prep(path):
    """Ensure the parent directory of an explicit --out path exists."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    return path


def _add_ingest_args(ap):
    ap.add_argument("input", help="source file (.md, .tex, .docx, .odt, "
                                  ".html, .wiki, groff)")
    ap.add_argument("--template", choices=TEMPLATES, default="report")
    ap.add_argument("--title")
    ap.add_argument("--subtitle")
    ap.add_argument("--author")
    ap.add_argument("--date")
    ap.add_argument("--label")
    ap.add_argument("--to", help="memo/brief template: the TO line")
    ap.add_argument("--cta", help="pitch template: call-to-action line")
    ap.add_argument("--contact-name", dest="contact_name",
                    help="pitch template: contact name in the CTA box")
    ap.add_argument("--contact-email", dest="contact_email",
                    help="pitch template: contact email in the CTA box")
    ap.add_argument("--out")


def cmd_ingest(a):
    from .ingest import blocks_from_file
    meta, blocks = blocks_from_file(a.input)

    # A leading H1 becomes the document title (and is lifted out of the body so
    # it does not repeat under the cover / RE line).
    if not meta.get("title") and blocks and blocks[0][0] == "h1":
        meta["title"] = plain_text(blocks[0][1])
        blocks = blocks[1:]
        # A name-list paragraph directly under the title is a byline: it
        # becomes the cover author line instead of stray body text.
        if not meta.get("author") and blocks and blocks[0][0] == "p":
            cand = plain_text(blocks[0][1]).strip()
            if _is_byline(cand):
                meta["author"] = (cand[3:].strip()
                                  if cand.lower().startswith("by ") else cand)
                blocks = blocks[1:]
    for key in ("title", "subtitle", "author", "date", "label",
                "to", "cta", "contact_name", "contact_email"):
        if getattr(a, key):
            meta[key] = getattr(a, key)
    meta.setdefault("title", os.path.splitext(os.path.basename(a.input))[0])

    if not blocks:
        raise SystemExit("No content parsed from input.")

    ext = EXT.get(a.template, "pdf")
    out_path = _prep(a.out) if a.out else os.path.join(
        _out_dir(), f"{safe_name(meta['title'])[:50]}.{ext}")
    build_doc(meta, blocks, a.template, out_path)
    print(f"Wrote {os.path.relpath(out_path)}  "
          f"({len(blocks)} blocks, {a.template} template)")


def cmd_slides(a):
    from .slides import write_theme
    out_path = _prep(a.out) if a.out else os.path.join(
        _out_dir(), "DGG_Slides_Template.pptx")
    write_theme(out_path)
    print(f"Wrote {os.path.relpath(out_path)}")


def cmd_wiki_css(a):
    from .wiki import mediawiki_css
    out_path = _prep(a.out) if a.out else os.path.join(
        _out_dir(), "DGG_MediaWiki_Common.css")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(mediawiki_css())
    print(f"Wrote {os.path.relpath(out_path)}  "
          "(paste into the wiki page MediaWiki:Common.css)")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    # Shorthand: `dggdoc somefile.md --template memo` == `dggdoc ingest ...`
    if argv and argv[0] not in ("ingest", "slides", "wiki-css") and \
            not argv[0].startswith("-"):
        argv = ["ingest", *argv]

    ap = argparse.ArgumentParser(
        prog="dggdoc", description="On-brand DGG document generation.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    ing = sub.add_parser("ingest", help="source file -> on-brand PDF/pptx/wiki")
    _add_ingest_args(ing)
    ing.set_defaults(fn=cmd_ingest)

    sl = sub.add_parser("slides", help="write the DGG Slides theme .pptx")
    sl.add_argument("--out")
    sl.set_defaults(fn=cmd_slides)

    wc = sub.add_parser("wiki-css", help="write MediaWiki Common.css")
    wc.add_argument("--out")
    wc.set_defaults(fn=cmd_wiki_css)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
