"""Build the two global overview COGs (canopy height, standard deviation).

Step 1 (``grid``): every tile of a layer is read once at 1125 x 1125 pixels,
its own fifth internal overview (1/375 degree, about 296 m at the equator),
over HTTPS from the copy the items link. The blocks go into one EPSG:4326
grid of the layer's values (255 where the producer has no data), written as
a tiled GeoTIFF under the scratch folder, with the value histogram in the
state. That is one ranged read per tile, not 693 GB of full-resolution pixels.

Step 2 (``render``): each grid is warped to Web Mercator at zoom 9 (305.7 m)
with average resampling over valid pixels, binned to the colours of
``tools/palette.py``, and written as an 8-bit RGBA DEFLATE COG with
nearest-neighbour internal overviews (a mean of two bin colours is a colour
no legend lists) and the band statistics embedded. Alpha is 0 where there is
no data. It is a picture for maps; the values are in the tiles. A third
overview, ``relsd``, bins the ratio of the two zoom-9 grids (sd / height, in
percent, where the height is 1 m or more): the relative standard deviation
that the paper uses to filter uncertain estimates. ``colour`` redoes only
the binning from the zoom-9 grids.

    python tools/make_overview.py grid --scratch /scratch/work/eth-global-canopy-height
    python tools/make_overview.py render --scratch /scratch/work/eth-global-canopy-height \
        --out work/publish
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import ColorInterp
from rasterio.transform import from_origin
from rasterio.windows import Window

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import COPY_HTTPS, LAYERS, NODATA, STATE, read_json, sha256_file, tile_origin, write_json  # noqa: E402
from palette import digest, lut_for  # noqa: E402

LEVEL = 4            # internal overview index: 36000 / 2**5 = 1125 px
PX = 1125
RES = 3 / PX
WORKERS = 8
ZOOM = 9
MERC = 20037508.342789244
GDAL_ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
    "GDAL_HTTP_MAX_RETRY": "6",
    "GDAL_HTTP_RETRY_DELAY": "3",
    "VSI_CACHE": "FALSE",
}


def extent(tiles: dict) -> tuple[int, int, int, int]:
    origins = [tile_origin(t) for t in tiles]
    return (min(o[0] for o in origins), min(o[1] for o in origins),
            max(o[0] for o in origins) + 3, max(o[1] for o in origins) + 3)


def grid(scratch: Path) -> None:
    state = read_json(STATE)
    tiles = state["tiles"]
    west, south, east, north = extent(tiles)
    width, height = (east - west) * PX // 3, (north - south) * PX // 3
    record = {}
    for layer in LAYERS:
        out = scratch / f"grid-{layer}.tif"
        data = np.full((height, width), NODATA, dtype=np.uint8)

        def read(tile: str):
            url = f"/vsicurl/{COPY_HTTPS}/{tiles[tile][layer]['key']}"
            with rasterio.Env(**GDAL_ENV), rasterio.open(url, overview_level=LEVEL) as src:
                if src.shape != (PX, PX) or src.nodata != NODATA or src.dtypes[0] != "uint8":
                    raise SystemExit(f"{tile} {layer}: overview {src.shape}, nodata {src.nodata}, "
                                     f"{src.dtypes[0]}; expected {PX} px uint8 nodata {NODATA}")
                return tile, src.read(1)

        done = 0
        with ThreadPoolExecutor(WORKERS) as pool:
            for tile, block in pool.map(read, sorted(tiles)):
                lon, lat = tile_origin(tile)
                col = (lon - west) * PX // 3
                row = (north - lat - 3) * PX // 3
                data[row:row + PX, col:col + PX] = block
                done += 1
                if done % 500 == 0 or done == len(tiles):
                    print(f"  {layer}: {done}/{len(tiles)} tiles read", flush=True)
        counts = np.zeros(256, np.int64)
        for start in range(0, height, 1024):
            counts += np.bincount(data[start:start + 1024].ravel(), minlength=256)
        profile = {"driver": "GTiff", "width": width, "height": height, "count": 1,
                   "dtype": "uint8", "crs": "EPSG:4326", "nodata": NODATA,
                   "transform": from_origin(west, north, RES, RES), "tiled": True,
                   "blockxsize": 512, "blockysize": 512, "compress": "DEFLATE",
                   "bigtiff": "YES"}
        with rasterio.open(out, "w", **profile) as dst:
            dst.write(data, 1)
        del data
        record[layer] = {"histogram": {str(v): int(c) for v, c in enumerate(counts)
                                       if c and v != NODATA},
                         "nodata_pixels": int(counts[NODATA])}
        print(f"{layer}: grid {width} x {height} written to {out}", flush=True)
    state["overview_grid"] = {"level_px": PX, "bbox": [west, south, east, north], **record}
    write_json(STATE, state)


def render(scratch: Path, out_dir: Path) -> None:
    state = read_json(STATE)
    west, south, east, north = state["overview_grid"]["bbox"]
    res = 2 * MERC / (256 * 2 ** ZOOM)
    # Snap the frame to the zoom-9 pixel grid, so the overview's pixels are
    # the web map's pixels.
    def merc_y(lat):
        return 6378137.0 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    xmin = -MERC + math.floor((west * MERC / 180 + MERC) / res) * res
    xmax = -MERC + math.ceil((east * MERC / 180 + MERC) / res) * res
    ymin = MERC - math.ceil((MERC - merc_y(south)) / res) * res
    ymax = MERC - math.floor((MERC - merc_y(min(north, 85.0511))) / res) * res
    records = state.setdefault("overviews", {})
    for layer in LAYERS:
        src = scratch / f"grid-{layer}.tif"
        warped = scratch / f"warped-{layer}.tif"
        if warped.exists() and warped.stat().st_mtime > src.stat().st_mtime:
            print(f"{layer}: reusing {warped}", flush=True)
            continue
        subprocess.run([
            "gdalwarp", "-q", "-overwrite", "-t_srs", "EPSG:3857",
            "-te", repr(xmin), repr(ymin), repr(xmax), repr(ymax), "-tr", repr(res), repr(res),
            "-r", "average", "-srcnodata", str(NODATA), "-dstnodata", str(NODATA),
            "-wo", "NUM_THREADS=8", "-multi", "-wm", "4096",
            "-co", "TILED=YES", "-co", "COMPRESS=DEFLATE", "-co", "BIGTIFF=YES",
            str(src), str(warped)], check=True)
    for layer in (*LAYERS, "relsd"):
        records[layer] = colour(scratch, out_dir, layer)
    write_json(STATE, state)


def strips(scratch: Path, layer: str):
    """(window, values) over the zoom-9 grid of a layer, 2048 rows at a time.
    ``relsd`` is derived here from the height and sd grids: sd / height in
    whole percent where the height is 1 m or more, else nodata."""
    if layer != "relsd":
        with rasterio.open(scratch / f"warped-{layer}.tif") as ds:
            yield ds.profile, None
            for start in range(0, ds.height, 2048):
                window = Window(0, start, ds.width, min(2048, ds.height - start))
                yield window, ds.read(1, window=window)
        return
    with rasterio.open(scratch / "warped-height.tif") as h, \
            rasterio.open(scratch / "warped-sd.tif") as sd:
        if (h.shape, h.transform) != (sd.shape, sd.transform):
            raise SystemExit("the height and sd grids differ in shape or transform")
        yield h.profile, None
        for start in range(0, h.height, 2048):
            window = Window(0, start, h.width, min(2048, h.height - start))
            hv = h.read(1, window=window).astype(np.float32)
            sv = sd.read(1, window=window).astype(np.float32)
            ok = (hv != NODATA) & (sv != NODATA) & (hv >= 1)
            rel = np.full(hv.shape, NODATA, np.uint8)
            rel[ok] = np.minimum(np.rint(100 * sv[ok] / hv[ok]), 254).astype(np.uint8)
            yield window, rel


def colour(scratch: Path, out_dir: Path, layer: str) -> dict:
    """Bin one layer's zoom-9 grid to RGBA and write it as a COG."""
    lut = lut_for(layer)
    out = out_dir / f"overview-{layer}.tif"
    source = (f"{COPY_HTTPS}/canopy-height-2020/{layer}/tiles/" if layer != "relsd" else
              "sd / height of the height and sd overviews, in percent")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = scratch / f"rgba-{layer}.tif"
    # Colour in strips of rows: the zoom-9 grid is about 11 Gpx, too big
    # to hold as RGBA in memory.
    counts = np.zeros(256, np.int64)
    gen = strips(scratch, layer)
    src_profile, _ = next(gen)
    profile = {"driver": "GTiff", "width": src_profile["width"],
               "height": src_profile["height"], "count": 4, "dtype": "uint8",
               "crs": src_profile["crs"], "transform": src_profile["transform"],
               "tiled": True, "blockxsize": 512, "blockysize": 512,
               "compress": "DEFLATE", "photometric": "RGB", "bigtiff": "YES",
               "num_threads": "8"}
    with rasterio.open(tmp, "w", **profile) as dst:
        dst.colorinterp = [ColorInterp.red, ColorInterp.green, ColorInterp.blue,
                           ColorInterp.alpha]
        for window, values in gen:
            counts += np.bincount(values.ravel(), minlength=256)
            dst.write(np.moveaxis(lut[values], -1, 0), window=window)
        for band, stats in enumerate(rgba_statistics(counts, lut), start=1):
            dst.update_tags(band, **stats)
    subprocess.run([
        "gdal_translate", "-q", "-of", "COG", "-co", "COMPRESS=DEFLATE", "-co", "LEVEL=9",
        "-co", "PREDICTOR=2", "-co", "BLOCKSIZE=512", "-co", "RESAMPLING=NEAREST",
        "-co", "OVERVIEWS=IGNORE_EXISTING", "-co", "BIGTIFF=IF_SAFER",
        "-co", "NUM_THREADS=8", "-mo", f"source={source}",
        "-mo", f"resampling=average of each tile's {PX} px internal overview, warped to "
               f"EPSG:3857 zoom {ZOOM}",
        str(tmp), str(out)], check=True)
    tmp.unlink()
    with rasterio.open(out) as ds:
        shape, tr = [ds.height, ds.width], list(ds.transform)[:6]
    print(f"{layer}: {out} {out.stat().st_size:,} bytes, {shape}", flush=True)
    return {"size": out.stat().st_size, "sha256": sha256_file(out),
            "shape": shape, "transform": tr, "zoom": ZOOM, "palette": digest(layer),
            "histogram": {str(v): int(c) for v, c in enumerate(counts)
                          if c and v != NODATA}}


def rgba_statistics(counts: np.ndarray, lut: np.ndarray) -> list[dict]:
    """GDAL STATISTICS_* metadata of each RGBA band from a value histogram:
    colour bands over the mapped pixels (alpha 255), alpha over all pixels."""
    counts = counts.astype(np.float64)
    valid = counts * (lut[:, 3] > 0)
    total = counts.sum()
    out = []
    for band in range(4):
        weights = counts if band == 3 else valid
        values = lut[:, band].astype(np.float64)
        n = weights.sum()
        present = weights > 0
        mean = float((weights * values).sum() / n) if n else 0.0
        std = float(np.sqrt((weights * (values - mean) ** 2).sum() / n)) if n else 0.0
        out.append({
            "STATISTICS_MINIMUM": f"{values[present].min():g}" if n else "0",
            "STATISTICS_MAXIMUM": f"{values[present].max():g}" if n else "0",
            "STATISTICS_MEAN": f"{mean:.6f}", "STATISTICS_STDDEV": f"{std:.6f}",
            "STATISTICS_VALID_PERCENT": f"{100 * n / total:.4f}" if total else "0",
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["grid", "render", "colour"])
    ap.add_argument("--layers", nargs="+", default=[*LAYERS, "relsd"],
                    help="colour: the layers to bin again from the zoom-9 grids")
    ap.add_argument("--scratch", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("work/publish"))
    args = ap.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    if args.step == "grid":
        grid(args.scratch)
    elif args.step == "render":
        render(args.scratch, args.out)
    else:
        state = read_json(STATE)
        for layer in args.layers:
            state.setdefault("overviews", {})[layer] = colour(args.scratch, args.out, layer)
        write_json(STATE, state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
