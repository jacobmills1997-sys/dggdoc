# Digital Ground Game PDF Styleguide

The brand rules for DGG documents (reports, memos, briefs, one-pagers) and the
library that enforces them. Palette and type are pulled from the live site
(digitalgroundgame.org), not invented. Goal: outward materials read as on-brand
and understated, never like a designed marketing flyer.

## Architecture

The library is the installable `dggdoc` package (`pip install -e .`, CLI
`dggdoc`); root scripts are content and back-compat shims.

- `dggdoc/brand.py` is the base layer. It owns the palette, fonts, type scale,
  and layout primitives as the `DGGDoc(FPDF)` class, plus the block IR
  renderer. This file is the machine-enforced version of this document. If the
  two disagree, the code wins; fix this doc.
- `dggdoc/templates.py` holds the content-free layout classes, each taking
  `(meta, blocks)`:
  - `Report` = multi-page (cover, running header/footer, auto page breaks). A
    leading Foreword/Preface section renders on the cover page.
  - `Memo` = short memo/brief (masthead, TO/FROM/DATE/RE header, body).
  - `Pitch` = outward pitch (masthead, big title, body, red-bar CTA close).
  - `OnePager` = generic single page (sets `.overflowed` if content spills).
  - Fully bespoke fixed layouts (multi-column one-pagers and the like)
    subclass `DGGDoc` directly and hand-place content with the primitives.
- `dggdoc/ingest/` turns source files into blocks: Markdown (`markdown-it-py`),
  LaTeX (`pylatexenc`), Word `.docx` (`python-docx`), and stdlib-only parsers
  for LibreOffice `.odt`, HTML, MediaWiki wikitext, and groff (man/ms). The
  block IR is the seam that lets any input format reach any output.
- `dggdoc/slides.py` is the same brand as a 16:9 Google Slides / PowerPoint
  theme (`.pptx` via python-pptx). It also renders the block IR:
  `blocks_to_pptx(meta, blocks)` auto-populates the themed layouts (h1 ->
  section divider, h2 -> content slide with its following body, paginated;
  table -> its own slide).
- `dggdoc/wiki.py` is the brand for the org wiki (MediaWiki, the Wikipedia
  engine): `blocks_to_wikitext(meta, blocks)` emits a paste-ready page body,
  and `mediawiki_css()` emits the on-brand `MediaWiki:Common.css`.
- `dggdoc/render.py` + `dggdoc/cli.py`: template dispatch (`build_doc`) and the
  `dggdoc` command (`ingest`, `slides`, `wiki-css`).
- `dggdoc/fonts/` holds the six bundled TTFs; they ship inside the package.
- `out/` is where scripts write. `fpdf2` and the parser a format needs
  auto-install on first run (`ensure_package`), so scripts work uninstalled.

New document type: `from dggdoc import DGGDoc, ...`, subclass it, implement
`build()`, use the primitives below. Do not re-declare colors, fonts, or
spacing locally.

## Palette (site CSS variables)

| Role | Name | Hex | RGB | Use |
|------|------|-----|-----|-----|
| Brand blue | `BRAND` | #1144ff | 17,68,255 | headings, rules, links, structure |
| Dark blue | `DARK` | #123ede | 18,62,222 | wordmark, "DGG" mark |
| Accent red | `RED` | #ff0f43 | 255,15,67 | ONE element per page, no more |
| Charcoal | `INK` | #242424 | 36,36,36 | body text |
| Near-white blue | `PAPER` | #fbfcff | 251,252,255 | page background |
| Periwinkle | `PERI` | #a6b9ff | 166,185,255 | thin section rules, box outlines |
| Muted | `MUTED` | #5b6472 | 91,100,114 | secondary text, meta, captions |
| White | `WHITE` | #ffffff | 255,255,255 | box fills |

Red is a scalpel. One accent per page (a callout bar, a label, a "ready to run"
line). Two reds on a page means one is wrong.

## Type

Two families, both bundled static instances so output is deterministic:

- **Roboto Condensed** (`Cond`, `CondBlack`): wordmark, headings, labels, section
  heads. Condensed carries the brand voice.
- **Roboto** (`Roboto`): all body, bullets, captions, meta.

Line height is `lh_for(pt) = pt * 0.352778 * 1.30` (1.30 leading) everywhere.
Do not hand-set leading.

Size scale (points), by role:

| Role | Family / style | Size |
|------|----------------|------|
| Wordmark (cover) | CondBlack | 30 |
| Wordmark (masthead) | CondBlack | 19 |
| Document title (cover) | CondBlack | 22 |
| H1 (page heading) | CondBlack | 15 |
| Big statement line | CondBlack | 19 |
| H2 (`section`) | Cond B | 10.5 |
| Body | Roboto | 9.5 to 10 |
| Bullets | Roboto | 9 to 9.5 |
| Meta / caption / footer | Roboto | 8.5 |
| Running header | Cond | 8 |

## Spacing

- Page: US Letter, portrait, mm units.
- Margins: one-pager `16 / 14 / 16` (L/T/R); report `18 / 24 / 18` with an 18mm
  bottom auto-break margin to clear the footer.
- Two-column gutter: 8mm (`col_pair`). Three-column: 6mm.
- Section rule: 0.35mm periwinkle line, 1.0mm below the heading text (widened
  from 0.4mm to stop round-bottomed caps like G/D from clipping it).
- Masthead / divider rules: 1.1mm brand blue.

## Primitives (`DGGDoc`)

Structure:
- `paint_page()` fills the current page with `PAPER`. Call right after
  `add_page()` in fixed layouts, or from `header()` in flowing docs.
- `masthead(label, label_link=None, wordmark_link=DGG_URL)`: wordmark left,
  right-aligned label, brand rule under. Top of every one-pager page.
- `h1(title, x=None, w=None)`: page heading, CondBlack over a 0.6mm brand rule.
- `section(title, x, w, link=None)`: H2. Blue Cond Bold over a thin periwinkle
  rule. The workhorse subhead.
- `h3(title, x=None, w=None)`: charcoal Cond Bold, no rule. Third tier.
- `col_pair(left_fn, right_fn, gap=8.0)`: two equal columns; each callback gets
  `(x, w)`; y advances to the taller column.
- `rule(y, color=BRAND, width=1.0)`: full content-width horizontal line.
- `block_table(header, rows, x=None, w=None)`: brand-blue heading row (white
  bold), charcoal body, thin periwinkle horizontal rules.
- `ensure_space(need_mm)`: page-break if less than need_mm remains, so a heading
  or table is not orphaned at a page foot (no-op when auto page break is off).
- `render_blocks(blocks, x=None, w=None)`: renders the block IR. Blocks:
  `h1/h2/h3`, `p`, `ul`, `ol`, `callout`, `note`,
  `table {header, rows}`. Every template and every ingester funnels through it.

Text:
- `para(text, x, w, size=9.5, color=INK, family="Roboto", style="", gap=1.6,
  align="L")`: markdown paragraph, advances y by `gap` after.
- `bullets(items, x, w, size=9, numbered=False)`: dot or numbered list.
- `rtext(y, s, size, family, style, color, link=None)`: one right-aligned line.
- `accent_box(blocks, x, w, red_bar=True, outline=False)`: white card. Default is
  a red left bar (the page's accent). `red_bar=False, outline=True` is the quiet
  periwinkle-outlined "note" variant. `blocks` is a list of
  `(text, family, style, size, color)`.
- `measure(text, w, size, family, style)`: dry-run height, used by `accent_box`
  to size cards before drawing.

Helpers: `f(family, style, size, color)` sets font+color in one call;
`lh_for(size)`; `safe_name(name)` for filenames.

## Ingesting source files (`dggdoc ingest`)

Authors write in Markdown, LaTeX, Word, LibreOffice, HTML, wikitext, or groff;
`dggdoc ingest` (or root `ingest.py`) parses to blocks and renders on-brand.
Google Docs: export as `.docx`, `.md`, or `.html` first, then ingest the file
(no live Drive connection).

```
dggdoc ingest plan.md                          # -> report PDF
dggdoc ingest memo.tex --template memo         # also: brief, pitch, onepager
dggdoc ingest doc.docx --title "Q3 Plan" --author DGG --out out/x.pdf
dggdoc ingest page.wiki                        # wiki page -> branded PDF
dggdoc ingest plan.md --template slides        # themed .pptx deck
dggdoc ingest plan.md --template wikitext      # -> MediaWiki page body
```

Parsers: markdown-it-py (`.md`), pylatexenc (`.tex`), python-docx (`.docx`),
auto-installed on first use; `.odt`, `.html`, `.wiki`, and groff
(`.man .ms .roff .1`-`.9`) are stdlib-only.

Mapping: headings 1/2/3 -> `h1/h2/h3` (deeper collapses to h3); paragraphs ->
`p`; bullet / ordered lists -> `ul` / `ol`; tables -> `table` (GFM tables in
Markdown, `tabular` in LaTeX, Word/ODT/HTML tables in document order, tbl in
groff, `{|...|}` in wikitext); blockquotes, code, and the Word/LibreOffice
Quote style -> `note`; a Markdown blockquote tagged `> [!IMPORTANT]` /
`[!WARNING]` / `[!CAUTION]` -> `callout` (`[!NOTE]` / `[!TIP]` -> `note`). A
leading H1 (or
a declared title: LaTeX `\title`, docx/odt title property, HTML `<title>`,
man `.TH`, ms `.TL`) becomes the document title and is lifted out of the body.
Inline: bold -> `**`, italic -> `__`, links -> `[text](url)`.

Fidelity is a deliberate subset. Images carry over from `.docx` (an `img`
block: inline in PDFs, own slide in decks, upload marker in wikitext); other
formats drop them. Dropped or flattened everywhere: footnotes, math, nested
lists past one level, inline code styling, and cell-level formatting inside
tables. LaTeX reads a practical macro set (sectioning, `textbf/textit/
emph/underline`, `itemize/enumerate`, `tabular`, `href/url`); unknown macros
degrade to their argument text. When a document must be exact, hand-author the
blocks instead.

## Google Slides / PowerPoint (`slides.py`)

`python3 slides.py` writes `out/DGG_Slides_Template.pptx` (16:9) as a real
**theme**, not just example slides: it restyles the slide master's built-in
layouts on-brand and sets the theme font + color scheme. After import the
layouts are selectable and the theme name/colors/fonts carry over.

Import: upload to Google Drive, open with Google Slides, File > Save as Google
Slides. Then New slide > pick a `DGG …` layout, or Slide > Apply layout to
restyle an existing slide; File > Import slides to reuse them in another deck.
Roboto / Roboto Condensed are native Google Fonts, so they resolve on import; no
embedding.

Selectable layouts: `DGG Title`, `DGG Section` (brand-blue), `DGG Content`
(masthead + blue title + blue bullets, mirrors the PDF), `DGG Two Content`,
`DGG Title Only`, `DGG Closing` (brand-blue CTA), `DGG Blank`.
Theme name "Digital Ground Game"; theme colors = the DGG palette; major/minor
fonts = Roboto Condensed / Roboto. Same palette constants as the PDFs, imported
from `dgg_pdf`.

The bundled DGG mark (`dggdoc/assets/DGG_LOGO_FULL.svg`, with derived opaque
PNGs) carries the brand: the title layout shows it as the hero (in place of the
text masthead), and every other layout gets it as a faint bottom-right watermark
(blue on light layouts, white on the brand-blue ones). It lives on the layouts,
so every slide inherits it. Regenerate the PNGs from the SVG with
`python3 dggdoc/assets/build_logo_pngs.py` (cairosvg + Pillow; dev-only).

Auto-build a deck from source: `python3 ingest.py doc.md --template slides`
(or `.tex` / `.docx`). Same parse as the PDF path; the block IR is segmented
into slides. Inline markdown markers are stripped for slide runs (plain text);
one clean caveat, bold/italic emphasis inside a slide line is dropped.

How it works, for future edits: backgrounds and placeholder positions use the
python-pptx high-level API on each layout; placeholder text formatting is set via
the placeholder's `a:lstStyle/a:lvl1pPr/a:defRPr` (NOT run fonts — those do not
propagate to slide text); decoration (wordmark, rules) is raw-XML `<p:sp>`
appended to the layout's shape tree (LayoutShapes has no `add_shape`); the logo
is a raw-XML `<p:pic>` whose image part is related via
`layout.part.get_or_add_image_part`, with `a:alphaModFix` for the watermark
opacity (LayoutShapes has no `add_picture` either); the theme font/color scheme
is an XML edit of the theme part. Verified via LibreOffice preview; confirm the
selectable-theme behavior by importing to Google Slides.

## The wiki (MediaWiki)

The org wiki runs MediaWiki. `dggdoc/wiki.py` keeps it on this styleguide:

- `dggdoc wiki-css` writes `MediaWiki:Common.css` generated from the palette
  constants in `dggdoc.brand`, so the wiki cannot drift from the documents.
  Headings render in Roboto Condensed over brand/periwinkle rules; links are
  brand blue (redlinks are the red accent); `wikitable` gets the brand-blue
  header row and periwinkle rules, mirroring `block_table`.
- `--template wikitext` exports any ingested document as a paste-ready page
  body. Callout/note blocks become `<div class="dgg-callout">` /
  `<div class="dgg-note">`, which the CSS styles like the PDF accent boxes.
- `.wiki` files ingest back through the same block IR, so pages round-trip:
  document -> wiki page, wiki page -> branded PDF.
- MediaWiki owns page titles, so export never emits one; `h1` blocks are `==`
  sections.

## Prose

Cold, not hot. Facts carry it. A number beats an assertion; if a claim has no
source, flag it rather than dress it up. Fix source typos. No em dashes in DGG
copy.

## Campaign facts

Campaign-specific attribution rules, points of contact, and copy-accuracy
checklists live in `CAMPAIGN_NOTES.md`, which stays local (never committed).
Check it before editing any outreach content.

## Gotchas

- **Markdown is on** in `para`, `bullets`, `accent_box`. fpdf2 markers:
  `**bold**`, `__italic__`, `--underline--`, `~~strike~~`, `[text](url)`. There
  is no escape syntax, so a literal marker in hand-written body copy misrenders
  (a stray `--` underlines the rest of the line). Reword hand-authored copy.
  The ingesters handle this automatically for source files by inserting a
  zero-width space between marker chars (`esc()` in `dggdoc/ingest/common.py`),
  so pasted `--`/`**` render as written.
- **`measure()` strips markdown links before the dry run** on purpose: fpdf2's
  `dry_run` aliases rather than copies the page annotation list, so measuring
  link text would leave stray clickable rectangles behind. Keep the strip.
- **Fonts ship inside the package** (`dggdoc/fonts/`). A missing font file
  fails fast with a clear message (`check_fonts`), not a raw traceback.
- **Flowing docs** (report) paint the background and draw the running header in
  `header()`, and the page number in `footer()`, both skipped on page 1 (the
  cover). Fixed docs (one-pager) call `paint_page()` and `masthead()` manually
  per page and leave `header`/`footer` empty.
