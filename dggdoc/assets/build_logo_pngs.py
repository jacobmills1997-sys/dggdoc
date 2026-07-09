#!/usr/bin/env python3
"""Regenerate the raster logo variants from DGG_LOGO_FULL.svg.

The slide theme (dggdoc/slides.py) embeds PNGs, not SVG: PowerPoint's SVG
support is inconsistent, so a high-resolution transparent raster is the reliable
carrier. This script renders the vector once, then colorizes the shape into the
two opaque variants the theme uses (blue for light slides / the title mark,
white for the brand-blue slides). Watermark opacity is applied at build time in
the .pptx XML (a:alphaModFix), not baked in here, so one opaque PNG per colour
serves both the hero mark and the faint corner watermark.

Dev-only; not imported at runtime. Requires cairosvg + Pillow:
    python3 dggdoc/assets/build_logo_pngs.py
Commit the resulting PNGs so runtime has no rasterizer dependency.
"""
import io
import os

import cairosvg
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "DGG_LOGO_FULL.svg")

DARK = (18, 62, 222)    # #123EDE  -- the DGG "mark" blue (styleguide)
WHITE = (255, 255, 255)
RENDER_WIDTH = 2400     # source viewBox is 370x220; ~6.5x for crisp scaling


def main():
    png = cairosvg.svg2png(url=SRC, output_width=RENDER_WIDTH, background_color=None)
    base = Image.open(io.BytesIO(png)).convert("RGBA")
    alpha = base.split()[3]
    bbox = alpha.getbbox()               # trim transparent margin to the ink box
    if bbox:
        base = base.crop(bbox)
        alpha = base.split()[3]

    def colorize(rgb):
        img = Image.new("RGBA", base.size, rgb + (0,))
        img.putalpha(alpha)              # opaque ink; edges keep coverage alpha
        return img

    for name, rgb in (("dgg_logo_blue.png", DARK), ("dgg_logo_white.png", WHITE)):
        colorize(rgb).save(os.path.join(HERE, name))
        print("wrote", name, base.size)


if __name__ == "__main__":
    main()
