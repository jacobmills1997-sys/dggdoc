#!/usr/bin/env python3
"""
Digital Ground Game -- runnable Report template demo.

The Report layout lives in the library (dggdoc.templates.Report); this script
is a self-describing example: run it and the PDF explains its own building
blocks. Copy this file and replace META/SECTIONS to hand-author a report, or
skip Python entirely and write Markdown/Word instead:

    dggdoc ingest yourdoc.docx --template report      (see AUTHORING.md)

    python3 report.py                   # writes out/<Title>.pdf
"""
import os

from dggdoc import Report, safe_name

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# ---- Document metadata (edit) --------------------------------------------
META = {
    "label": "Template Demo",
    "title": "The DGG Report, Explained by Itself",
    "subtitle": "Every building block a report can use, rendered once, with "
                "notes on when to use it.",
    "date": "2026",
    "author": "Digital Ground Game",
}

# ---- Content (edit) ------------------------------------------------------
# Each block is one of:
#   ("h1", "Heading")                       page-level heading
#   ("h2", "Subheading")                    section heading (blue, thin rule)
#   ("h3", "Sub-subheading")                third tier, charcoal, no rule
#   ("p",  "Body text with **markdown**.")  paragraph
#   ("ul", ["item", "item", ...])           bullet list
#   ("ol", ["item", "item", ...])           numbered list
#   ("callout", "Highlighted line.")        red-bar accent box
#   ("note",    "Boxed aside.")             outlined accent box
#   ("table", {"header": [...], "rows": [[...], ...]})
SECTIONS = [
    ("h1", "This is an h1: a page-level section"),
    ("p", "This paragraph is a p block. Inline styling uses fpdf2 markdown: "
          "**bold**, __italic__, and [links](https://digitalgroundgame.org) "
          "render on-brand automatically. Use one h1 per major section of the "
          "document; each gets the heavy rule above this text."),
    ("callout", "This is a callout: the red bar makes it the page's single "
                "accent. One per page, reserved for the line that matters."),
    ("h2", "This is an h2: the workhorse subheading"),
    ("p", "Use h2 to break a section into topics. It renders in brand blue, "
          "small caps, over a thin periwinkle rule."),
    ("ul", ["This is a ul: bullets for unordered points.",
            "Keep items to a line or two.",
            "Markdown works inside items: **bold**, __italic__, links."]),
    ("h3", "This is an h3: the third tier"),
    ("p", "Use h3 sparingly, for structure inside an h2 topic."),
    ("ol", ["This is an ol: numbered steps in order.",
            "Use it when sequence matters.",
            "Otherwise prefer plain bullets."]),
    ("note", "This is a note: the quiet outlined box for asides, caveats, and "
             "context that should not shout. Compare it to the callout above."),
    ("h1", "Tables and where content comes from"),
    ("p", "A table block renders with a brand-blue header row and periwinkle "
          "rules. The same blocks can be written in Markdown or Word instead "
          "of Python; see AUTHORING.md for the full mapping."),
    ("table", {"header": ["Block", "You write (Markdown)", "You write (Word)"],
               "rows": [["h1 / h2 / h3", "# / ## / ###", "Heading 1 / 2 / 3"],
                        ["ul / ol", "- item / 1. item", "bullet / numbered list"],
                        ["note", "> quoted text", "Quote style"],
                        ["callout", "> [!IMPORTANT] text", "(Markdown only)"]]}),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    pdf = Report(META, SECTIONS)
    pdf.build()
    path = os.path.join(OUT, f"{safe_name(META['title'])}.pdf")
    pdf.output(path)
    print("Wrote", os.path.relpath(path, os.path.dirname(os.path.abspath(__file__))))


if __name__ == "__main__":
    main()
