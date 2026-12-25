"""Colour bins of the two layers: one table for the overviews, the item
renders and the legends, so they always agree."""
from __future__ import annotations

import hashlib
import json

import numpy as np

# (lower bound inclusive, upper bound exclusive, hex colour, label). Values
# are whole metres; 255 is the producer's nodata. The bins were chosen from
# the value histograms that tools/make_overview.py records in the state.
BINS: dict[str, list[tuple[int, int, str, str]]] = {
    # Canopy top height, light to dark green; 0 m (bare ground, no canopy)
    # in a pale sand so that the basemap's coastlines still read through.
    "height": [
        (0, 1, "#f3efdc", "0 m (no canopy)"),
        (1, 5, "#dfe6a8", "1 to 4 m"),
        (5, 10, "#b5d47e", "5 to 9 m"),
        (10, 15, "#80bc63", "10 to 14 m"),
        (15, 20, "#4ea24f", "15 to 19 m"),
        (20, 25, "#2a8641", "20 to 24 m"),
        (25, 30, "#146a36", "25 to 29 m"),
        (30, 40, "#08502b", "30 to 39 m"),
        (40, 255, "#03301b", "40 m and more"),
    ],
    # Predictive standard deviation, pale yellow (confident) to dark purple.
    "sd": [
        (0, 2, "#fcf6bf", "0 to 1 m"),
        (2, 4, "#fdd18d", "2 to 3 m"),
        (4, 6, "#fba16a", "4 to 5 m"),
        (6, 8, "#ef6a5c", "6 to 7 m"),
        (8, 10, "#cf4370", "8 to 9 m"),
        (10, 15, "#9b2f80", "10 to 14 m"),
        (15, 255, "#5a167c", "15 m and more"),
    ],
    # Relative uncertainty: the standard deviation as a percentage of the
    # height (sd / height x 100), where the height is 1 m or more. The paper
    # filters estimates by this ratio ("relative standard deviation").
    # Values are whole percent, 254 meaning 254% or more.
    "relsd": [
        (0, 10, "#2c7bb6", "under 10%"),
        (10, 20, "#abd9e9", "10 to 19%"),
        (20, 40, "#ffffbf", "20 to 39%"),
        (40, 70, "#fdae61", "40 to 69%"),
        (70, 100, "#f46d43", "70 to 99%"),
        (100, 255, "#a50026", "100% and more"),
    ],
}


def rgb(hex_colour: str) -> list[int]:
    h = hex_colour.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def lut_for(layer: str) -> np.ndarray:
    """256 x RGBA lookup table; values outside every bin (and 255) transparent."""
    lut = np.zeros((256, 4), np.uint8)
    for lo, hi, colour, _label in BINS[layer]:
        lut[lo:hi, :3] = rgb(colour)
        lut[lo:hi, 3] = 255
    lut[255] = 0
    return lut


def render_colormap(layer: str) -> dict[str, list[int]]:
    """The render extension's value -> RGBA form, for every value 0..254."""
    lut = lut_for(layer)
    return {str(v): [int(c) for c in lut[v]] for v in range(255)}


def legend(layer: str) -> list[dict]:
    return [{"label": label, "color": colour, "min": lo, "max": hi - 1 if hi < 255 else 254}
            for lo, hi, colour, label in BINS[layer]]


def digest(layer: str) -> str:
    """sha256 of a layer's bins: the overview record stores it, and the build
    refuses an overview drawn with other bins than the legend's."""
    return hashlib.sha256(json.dumps(BINS[layer]).encode()).hexdigest()
