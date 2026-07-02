# Authoring DGG documents

Write in whatever tool you already use. `dggdoc` turns the file into an
on-brand DGG document; you never touch fonts, colors, or layout. This guide is
the whole workflow: pick a document type, write, run one command.

## 1. Pick the document type

| Template | What you get | Use it for |
|----------|--------------|------------|
| `report` | Multi-page PDF: cover page, running header, page numbers | Plans, research, anything past ~2 pages |
| `memo` | Short PDF: masthead + TO/FROM/DATE/RE header | Internal decisions, instructions |
| `brief` | Same as memo, labeled BRIEF | Background for a meeting or person |
| `pitch` | PDF: big title up top, red call-to-action box at the end | Outward asks: partners, venues, funders |
| `onepager` | Single page with masthead (warns if content spills) | Handouts, leave-behinds |
| `slides` | 16:9 PowerPoint / Google Slides deck on the DGG theme | Presentations |
| `wikitext` | MediaWiki page body for the org wiki | Wiki pages |

```bash
dggdoc ingest mydoc.docx --template memo
# no --template means report; python3 ingest.py works the same uninstalled
```

## 2. Write, export, ingest

- **Google Docs**: File > Download > **Microsoft Word (.docx)** (best) or
  **Markdown (.md)**. Then `dggdoc ingest thefile.docx`.
- **Word / LibreOffice**: just save; `.docx` and `.odt` ingest directly.
- **Markdown**: ingests directly and supports the most features; recommended
  when you're comfortable writing it.
- Also accepted: HTML, LaTeX, MediaWiki wikitext (`.wiki`), groff/man.

## 3. Getting the look you want

Every input format maps to the same set of building blocks. The left column is
what appears in the PDF; use whichever source column matches your tool.

| You want | In Markdown | In Google Docs / Word / LibreOffice |
|----------|-------------|--------------------------------------|
| Document title on the cover | First `# Title` line | First **Heading 1** (or the Title style) |
| Big section heading (rule under it) | `# Heading` (after the title) | **Heading 1** |
| Blue subheading (small caps, thin rule) | `## Heading` | **Heading 2** |
| Small third-level heading | `### Heading` | **Heading 3** (deeper levels also) |
| Body text, **bold**, *italic* | `**bold**`, `*italic*` | Normal text, bold, italic |
| Clickable link | `[text](url)` | Insert link |
| Bullet list | `- item` | Bulleted list |
| Numbered list | `1. item` | Numbered list |
| Table (brand-blue header row) | GFM table | Insert table; first row is the header |
| Quiet outlined note box | `> quoted text` or `> [!NOTE] text` | **Quote** paragraph style (Word/LibreOffice) |
| Red-bar callout (the page's accent) | `> [!IMPORTANT] text` | Not expressible; use Markdown or ask for an edit |
| Image / chart / map | Not carried from Markdown | Insert image in the doc; `.docx` images carry into PDFs and slides |

Notes on the boxes: `[!NOTE]` and `[!TIP]` give the quiet outlined box;
`[!IMPORTANT]`, `[!WARNING]`, and `[!CAUTION]` give the red-bar callout. Use at
most one callout per page; the red bar is the brand's single accent.

### Title, subtitle, author, date

The title comes from the document itself (first Heading 1 / `# line`, LaTeX
`\title`, a real file title property). A short list of names directly under
the title ("A. Person, B. Person" or "By Someone") is read as the byline and
becomes the author line on the cover. Everything else is a flag:

```bash
dggdoc ingest plan.docx --subtitle "What this covers" --author "Field Team" --date "July 2026"
```

`--title` overrides the detected title; `--label` changes the small red/muted
tag (e.g. INTERNAL REPORT). Memos read `--author` as FROM and the title as RE.

### What does NOT carry over

Images carry over from `.docx` only (inline in PDFs, one slide each in decks,
an upload-me marker in wiki output); other formats drop them. Footnotes, math,
comments, and colors/fonts you set by hand are dropped everywhere; nested
lists flatten to one level. The brand layer owns all styling, which is the
point. If a document must be exact, it can be hand-built in Python instead
(see below).

## 4. Slides specifics

`--template slides` builds a themed deck from the same document: each
**Heading 1 becomes a section-divider slide**, each **Heading 2 starts a new
content slide** titled by it (its following text/bullets fill the body,
spilling to continuation slides automatically), and each **table gets its own
slide**. Keep bullets short; slides truncate nothing but long paragraphs make
crowded slides. `dggdoc slides` (no input) writes the blank org theme with
selectable DGG layouts for hand-built decks.

## 5. Wiki specifics

`--template wikitext` writes a `.wiki` file you paste into the org wiki's
editor. Headings become `==` sections (the wiki owns the page title), and
note/callout boxes become styled boxes once the wiki has our CSS
(`dggdoc wiki-css`, paste into `MediaWiki:Common.css`). Existing wiki pages
ingest back the other way: `dggdoc ingest page.wiki --template report`.

## 6. Hand-building in Python (full control)

For bespoke layouts, author the blocks directly; the same building blocks
plus positioning primitives are available as a library:

```python
from dggdoc import Report, Memo, Pitch, OnePager

doc = Memo({"label": "Memo", "to": "Team", "from": "You",
            "date": "July 2026", "re": "Subject line"},
           [("p", "Body with **markdown**."),
            ("h2", "A subheading"),
            ("ul", ["first", "second"]),
            ("callout", "The one red highlight on this page."),
            ("note", "A quiet aside."),
            ("table", {"header": ["A", "B"], "rows": [["1", "2"]]})])
doc.build(); doc.output("out/memo.pdf")
```

Block kinds: `h1 h2 h3 p ul ol callout note table`. For fully custom pages
(like the two-page creator one-pager in `generate.py`), subclass
`dggdoc.DGGDoc` and use the primitives documented in `STYLEGUIDE.md`.

## 7. Command reference

```bash
dggdoc ingest INPUT [--template report|memo|brief|pitch|onepager|slides|wikitext]
                    [--title T] [--subtitle S] [--author A] [--date D]
                    [--label L] [--out PATH]
dggdoc slides   [--out PATH]     # blank org slide theme (.pptx)
dggdoc wiki-css [--out PATH]     # MediaWiki:Common.css for the org wiki
```

Outputs land in `./out/` unless `--out` says otherwise. Without installing,
`python3 ingest.py ...` and `python3 slides.py` from the repo do the same.
