"""Draw the catalog's icon, catalog/_assets/icon.png: a canopy profile in the
height legend's colours on a white disc. Generic artwork made here, not the
producer's branding.

    python tools/icon.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CATALOG  # noqa: E402
from palette import BINS, rgb  # noqa: E402

SIZE = 256
OUT = CATALOG / "_assets" / "icon.png"


def main() -> int:
    scale = 4  # draw large, then downsample for smooth edges
    s = SIZE * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([0, 0, s - 1, s - 1], fill=(255, 255, 255, 255))
    colours = [rgb(c) for _lo, _hi, c, _label in BINS["height"]][1:]
    n = 15
    ground = int(s * 0.76)
    width = s * 0.7 / n
    left = s * 0.15
    for i in range(n):
        # A canopy profile: short at the edges, tallest in the middle.
        t = math.sin(math.pi * (i + 0.5) / n)
        height = 0.12 + 0.46 * t * (0.85 + 0.15 * math.cos(i * 2.1))
        colour = colours[min(len(colours) - 1, int(height / 0.58 * len(colours)))]
        x0 = left + i * width
        draw.rounded_rectangle([x0 + width * 0.08, ground - height * s, x0 + width * 0.92, ground],
                               radius=int(width * 0.4), fill=(*colour, 255))
    draw.rectangle([s * 0.12, ground, s * 0.88, ground + s * 0.03], fill=(*rgb("#8c7a5b"), 255))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.resize((SIZE, SIZE), Image.LANCZOS).save(OUT, optimize=True)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
