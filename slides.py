#!/usr/bin/env python3
"""
Back-compat shim: the slide theme moved into the dggdoc package.

    python3 slides.py            # writes out/DGG_Slides_Template.pptx

is the same as `dggdoc slides`. See dggdoc/slides.py for the theme and
blocks_to_pptx, and its module docstring for Google Slides import steps.
"""
import os

from dggdoc.cli import main

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    main(["slides", "--out",
          os.path.join(HERE, "out", "DGG_Slides_Template.pptx")])
