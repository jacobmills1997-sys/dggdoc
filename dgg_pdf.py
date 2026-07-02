#!/usr/bin/env python3
"""
Back-compat shim: the brand layer moved into the dggdoc package.

Old code did `from dgg_pdf import DGGDoc, BRAND, ...`; new code should do
`from dggdoc import ...` (or `from dggdoc.brand import ...`). This shim keeps
the old import path working. Fonts now ship inside dggdoc/fonts.
"""
from dggdoc.brand import (  # noqa: F401
    DGGDoc, ensure_package, check_fonts, lh_for, safe_name,
    BRAND, DARK, RED, INK, PAPER, PERI, MUTED, WHITE, DGG_URL,
    FONT_FILES, FONTS, PT,
)
