#!/usr/bin/env python3
"""
Digital Ground Game -- runnable Memo template demo.

The Memo layout lives in the library (dggdoc.templates.Memo); this script is a
self-describing example: run it and the PDF explains the memo format. Copy
this file and replace META/BODY to hand-author a memo, or skip Python and
write Markdown/Word instead:

    dggdoc ingest yourdoc.md --template memo          (see AUTHORING.md)

    python3 memo.py                     # writes out/Memo_<Re>.pdf

BODY uses the same typed blocks as report.py, so the same content can feed
either template.
"""
import os

from dggdoc import Memo, safe_name

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# ---- Memo header (edit) --------------------------------------------------
META = {
    "label": "Memo",
    "to": "Whoever must act on this",
    "from": "Whoever is accountable for it",
    "date": "2026",
    "re": "The DGG memo format, explained by itself",
}

# ---- Body (edit) ---------------------------------------------------------
BODY = [
    ("p", "A memo is the short form: one subject, one page if possible. The "
          "TO/FROM/DATE/RE header above comes from META; this body is a list "
          "of blocks, the same kinds report.py uses."),
    ("h2", "Structure that works"),
    ("ol", ["Open with why the reader is getting this memo.",
            "Give the decision, instruction, or finding early.",
            "Keep supporting detail below the fold.",
            "End with who does what by when."]),
    ("callout", "The callout is the one red accent on the page: use it for "
                "the single line the reader must not miss."),
    ("h2", "Things a memo should not do"),
    ("ul", ["Bury the point under background.",
            "Carry more than one subject; write two memos.",
            "Use heat where a number would do."]),
    ("note", "The note box is for asides and caveats. The brief template "
             "gives this same layout labeled BRIEF."),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    pdf = Memo(META, BODY)
    pdf.build()
    path = os.path.join(OUT, f"Memo_{safe_name(META['re'])[:40]}.pdf")
    pdf.output(path)
    print("Wrote", os.path.relpath(path, os.path.dirname(os.path.abspath(__file__))))


if __name__ == "__main__":
    main()
