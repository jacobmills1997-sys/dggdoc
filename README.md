# dggdoc - Digital Ground Game document generation

On-brand DGG documents generated in pure Python: PDF reports, memos, briefs,
pitches, one-pagers, a Google Slides / PowerPoint theme, and MediaWiki pages
for the org wiki. Everything shares one brand layer pulled from the
digitalgroundgame.org palette and type, so every output looks like DGG by
construction.

- **Writing a document?** Read `AUTHORING.md` - pick a document type, write in
  Google Docs / Word / Markdown / almost anything, run one command.
- **Brand spec / extending the library?** Read `STYLEGUIDE.md`.

## Setup

Nothing required for script use: fpdf2 (and any parser a format needs)
auto-installs on first run. To install the library + CLI properly:

```bash
pip install -e .          # or: pip install -e ".[all]" for every parser
dggdoc --help
```

On any other device, install straight from GitHub (fonts are bundled, no other
setup):

```bash
pip install "dggdoc[all] @ git+https://github.com/jacobmills1997-sys/dggdoc.git"
# or clone and run the scripts directly; python3 is the only prerequisite
```

## Quick start: any document into any DGG format

```bash
dggdoc ingest plan.docx                        # -> out/<title>.pdf (report)
dggdoc ingest notes.md    --template memo
dggdoc ingest background.odt --template brief
dggdoc ingest ask.md      --template pitch --author "DGG"
dggdoc ingest handout.md  --template onepager  # warns if it spills a page
dggdoc ingest plan.docx   --template slides    # themed .pptx deck
dggdoc ingest plan.docx   --template wikitext  # MediaWiki page body (.wiki)
dggdoc ingest page.wiki   --template report    # wiki page -> branded PDF
```

Accepted inputs: `.md .markdown .txt` / `.docx` / `.odt` / `.html .htm` /
`.tex .latex` / `.wiki .mediawiki .mw` / groff (`.man .ms .roff .1`-`.9`).
Google Docs: File > Download > .docx (or .md), then ingest the file. Document
types, formatting mappings (headings, tables, note boxes, callouts), and all
flags are in `AUTHORING.md`. `python3 ingest.py ...` works uninstalled.

## Use it as a library

```python
from dggdoc import blocks_from_file, build_doc, Report, Memo, Pitch, OnePager

meta, blocks = blocks_from_file("plan.md")
build_doc(meta, blocks, "report", "out/plan.pdf")

# or hand-author blocks and pick a template yourself:
doc = Pitch({"title": "The ask", "cta": "Ready to talk?",
             "contact_name": "Your Name",
             "contact_email": "you@example.org"},
            [("p", "Body copy with **markdown**."), ("ul", ["one", "two"])])
doc.build(); doc.output("out/pitch.pdf")
```

Block kinds: `h1 h2 h3 p ul ol callout note table`. New document type: subclass
`dggdoc.DGGDoc`, implement `build()`, use the primitives (see `STYLEGUIDE.md`).

## Make the org slide theme

```bash
dggdoc slides              # or: python3 slides.py
```

Writes a real theme with selectable layouts, not just example slides. Upload
the `.pptx` to Google Drive, open with Google Slides, then File > Save as
Google Slides. New slide > pick a `DGG ...` layout (Title, Section, Content,
Two Content, Title Only, Closing, Blank), or Slide > Apply layout on an
existing slide; File > Import slides to reuse them elsewhere. Fonts resolve to
Roboto / Roboto Condensed automatically. (Confirm the selectable-theme behavior
on your first import; it can't be tested outside Google Slides.)

## The wiki (MediaWiki)

The org wiki runs MediaWiki (the engine behind Wikipedia). Two directions:

```bash
dggdoc wiki-css                                # -> out/DGG_MediaWiki_Common.css
dggdoc ingest plan.md --template wikitext      # -> paste-ready page body
dggdoc ingest page.wiki --template report      # wiki page -> branded PDF
```

Paste the CSS into the wiki page `MediaWiki:Common.css` to put the whole wiki
on-brand (palette and fonts come from `dggdoc.brand`, so the wiki cannot drift
from the documents). Exported pages use `dgg-callout` / `dgg-note` classes that
the CSS defines, and round-trip back through the `.wiki` ingester.

## Layout

- `dggdoc/` - the library (installable package):
  - `brand.py` - palette, fonts, type scale, the `DGGDoc(FPDF)` base class and
    layout primitives, and the block IR renderer.
  - `templates.py` - `Report`, `Memo`, `Pitch`, `OnePager` layout classes
    (content-free; you pass meta + blocks).
  - `ingest/` - parsers: Markdown, LaTeX, Word `.docx`, LibreOffice `.odt`,
    HTML, MediaWiki wikitext, and groff (man/ms). All return the same block IR.
  - `slides.py` - the 16:9 Slides/PowerPoint theme and `blocks_to_pptx`.
  - `wiki.py` - block IR -> MediaWiki wikitext, plus the on-brand
    `MediaWiki:Common.css` for the org wiki.
  - `render.py` / `cli.py` - template dispatch and the `dggdoc` command.
  - `fonts/` - bundled Roboto / Roboto Condensed TTFs (ship with the package).
  - `assets/` - the bundled DGG logo mark (SVG source + derived PNGs), used as
    the slide-title hero and the bottom-right watermark.
- Root scripts (all runnable directly):
  - `ingest.py` / `slides.py` / `dgg_pdf.py` - thin shims into the package.
  - `report.py` / `memo.py` - runnable demos of the Report/Memo templates with
    self-describing example content; copy one as a starting point for a
    hand-authored document. Fully bespoke fixed layouts subclass `DGGDoc`
    directly and hand-place content with the primitives (`STYLEGUIDE.md`).
- `out/` - generated files.

## Design (matches the DGG website)

Palette, fonts, type scale, spacing, primitives, and prose rules are documented
in `STYLEGUIDE.md` and enforced by `dggdoc/brand.py`. Brand colors come from the
digitalgroundgame.org CSS variables; fonts are the site's Roboto stack,
embedded as static per-style TTFs.
