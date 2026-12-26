"""Write the whole catalog tree under catalog/ from the state.

Every STAC object, README.md, AGENTS.md and style under catalog/ comes from
here (the prose from tools/catalog_text.py). Nothing under catalog/ is
hand-written. The item JSON, the subcatalogs and items.parquet are
git-ignored: they are built from work/state/tiles.json and published.

    python tools/build_catalog.py                   # from work/state/tiles.json
    python tools/build_catalog.py --from-published  # fetch the published state first
"""
from __future__ import annotations

import argparse
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog_text as text  # noqa: E402
from common import (CATALOG, CONTACT, COG, COPY_HTTPS, COPY_ISSUE, COPY_REPO, DOI, HOSTING,  # noqa: E402
                    LAYERS, NODATA, PAPER_DOI, PIXEL, PORTOLAN_SCHEMA, PROJECT, PUBLIC, RECORD,
                    REPO, SHARE, STATE, TILE_PX, BROWSER, multihash, read_json,
                    sha256_file, tile_origin, write_json)
from palette import digest, legend, render_colormap  # noqa: E402

CID = "canopy-height-2020"
ROOT_ID = "eth-global-canopy-height"
ROOT_TITLE = "ETH Global Canopy Height 2020"
TITLE = "Global canopy height 2020, 10 m (ETH, Lang et al. 2023)"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
LICENSE_TITLE = "Creative Commons Attribution 4.0 International"
START, END = "2020-01-01T00:00:00Z", "2020-12-31T23:59:59Z"
MACRO, BLOCK = 60, 12
EXT = {
    "proj": "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "file": "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "raster": "https://stac-extensions.github.io/raster/v2.0.0/schema.json",
    "render": "https://stac-extensions.github.io/render/v2.0.0/schema.json",
    "item_assets": "https://stac-extensions.github.io/item-assets/v1.0.0/schema.json",
    "sci": "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "contacts": "https://stac-extensions.github.io/contacts/v1.0.0/schema.json",
}
LAYER = {
    "height": {
        "title": "Canopy top height",
        "unit": "m",
        "band": "canopy_height",
        "description": ("Canopy top height in whole metres (the GEDI RH98 metric the model "
                        "was trained on), one band of uint8, 255 where the producer masked "
                        "the pixel (built-up, snow, ice, permanent water) or has no data."),
    },
    "sd": {
        "title": "Predictive standard deviation of canopy height",
        "unit": "m",
        "band": "canopy_height_sd",
        "description": ("The model's predictive standard deviation of each height estimate, "
                        "in whole metres, one band of uint8, 255 where the height is no data."),
    },
}
# The three views the overviews and styles draw: the two layers, and the
# relative standard deviation derived from them.
VIEWS = {
    "height": "Canopy top height",
    "sd": "Predictive standard deviation of canopy height",
    "relsd": "Relative uncertainty (standard deviation as a share of height)",
}
CITATION = ("Lang, N., Jetz, W., Schindler, K., & Wegner, J. D. (2023). A high-resolution "
            "canopy height model of the Earth. Nature Ecology & Evolution, 7(11), 1778-1789. "
            f"https://doi.org/{PAPER_DOI}")
DATA_CITATION = ("Lang, N., Schindler, K., & Wegner, J. D. (2022). "
                 "ETH_GlobalCanopyHeight_10m_2020_version1 [Data set]. ETH Zurich. "
                 f"https://doi.org/{DOI}")
ATTRIBUTION = "ETH Global Canopy Height 2020 (Lang et al. 2023), CC BY 4.0"


# ---------------------------------------------------------------- helpers

def browser(rel_json: str) -> str:
    return BROWSER + f"{PUBLIC}/{rel_json}".removeprefix("https://")


def nav_links(rel_json: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(rel_json), "type": "text/html",
         "title": "Open in the data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Report a problem"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting repository on Source Cooperative"},
    ]


def doc_links(readme: str = "README", agents: str = "Agent guide") -> list[dict]:
    return [
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": readme},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": agents},
    ]


def corner(lon: int, lat: int) -> str:
    return (f"N{lat:02d}" if lat >= 0 else f"S{-lat:02d}") + \
        (f"E{lon:03d}" if lon >= 0 else f"W{-lon:03d}")


def group(tile: str, size: int) -> str:
    lon, lat = tile_origin(tile)
    return corner(-180 + ((lon + 180) // size) * size, -90 + ((lat + 90) // size) * size)


def macrotile(tile: str) -> str:
    return group(tile, MACRO)


def block(tile: str) -> str:
    return group(tile, BLOCK)


def order(name: str) -> tuple[int, int]:
    """North to south, then west to east."""
    lon, lat = tile_origin(name)
    return -lat, lon


def write_text(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.rstrip() + "\n")


def dump(path: Path, data: dict, compact: bool = False) -> None:
    """Write JSON: indented for tracked files, compact for the generated
    items, whose two 255-entry colormaps would otherwise be most of each file."""
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")) if compact else \
        json.dumps(data, indent=2, ensure_ascii=False)
    path.write_text(body + "\n")


def hosted_file(path: Path) -> dict:
    return {"file:size": path.stat().st_size, "file:checksum": multihash(sha256_file(path))}


# ---------------------------------------------------------------- items

def renders() -> dict:
    return {
        "height": {
            "title": "Canopy top height (m), binned as in the legend",
            "assets": ["height"], "nodata": NODATA, "resampling": "nearest",
            "colormap": render_colormap("height"),
        },
        "sd": {
            "title": "Predictive standard deviation (m), binned as in the legend",
            "assets": ["sd"], "nodata": NODATA, "resampling": "nearest",
            "colormap": render_colormap("sd"),
        },
    }


def tile_asset(tile: str, layer: str, meta: dict) -> dict:
    spec = LAYER[layer]
    asset = {
        "href": f"{COPY_HTTPS}/{meta['key']}",
        "type": COG,
        "roles": ["data", "visual"] if layer == "height" else ["data"],
        "title": f"{spec['title']}, tile {tile} (producer's COG, Boettiger Lab copy)",
        "description": (f"{spec['description']} 36000 x 36000 pixels at 1/12000 degree, "
                        "LZW, 1024 px blocks, six internal overviews. The producer's file, "
                        "byte for byte, as copied by the Boettiger Lab to the NRP S3 "
                        "endpoint (CORS, range reads)."),
        "file:size": meta["size"],
        "file:checksum": multihash(meta["sha256"]),
        "bands": [{"name": spec["band"], "description": spec["title"],
                   "data_type": "uint8", "nodata": NODATA, "unit": spec["unit"]}],
        "raster:sampling": "area",
        "raster:spatial_resolution": 10,
    }
    return asset


def item_for(tile: str, meta: dict, macro: str, blk: str) -> dict:
    lon, lat = tile_origin(tile)
    west, south, east, north = lon, lat, lon + 3, lat + 3
    assets = {layer: tile_asset(tile, layer, meta[layer]) for layer in LAYERS}
    # The copy's single-part ETags are MD5s: a cheap way to re-check a tile.
    md5 = {layer: meta[layer]["md5"] for layer in LAYERS if meta[layer].get("md5")}
    props = {
        "title": f"Canopy height 2020, tile {tile}",
        "datetime": None,
        "start_datetime": START,
        "end_datetime": END,
        "gsd": 10,
        "proj:code": "EPSG:4326",
        "proj:shape": [TILE_PX, TILE_PX],
        "proj:transform": [PIXEL, 0, west, 0, -PIXEL, north],
        "eth_gch:tile": tile,
        "eth_gch:macrotile": macro,
        "eth_gch:block": blk,
        "renders": renders(),
    }
    if md5:
        props["eth_gch:copy_md5"] = md5
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA, EXT["proj"], EXT["file"], EXT["raster"],
                            EXT["render"]],
        "id": tile,
        "collection": CID,
        "bbox": [west, south, east, north],
        "geometry": {"type": "Polygon", "coordinates": [[
            [west, south], [east, south], [east, north], [west, north], [west, south]]]},
        "properties": props,
        "links": [
            {"rel": "root", "href": "../../../../catalog.json", "type": "application/json",
             "title": ROOT_TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json",
             "title": f"Block {blk}"},
            {"rel": "collection", "href": "../../../collection.json",
             "type": "application/json", "title": TITLE},
            {"rel": "license", "href": LICENSE_URL, "type": "text/html", "title": LICENSE_TITLE},
        ],
        "assets": assets,
    }


# ---------------------------------------------------------------- collection

def overview_asset(layer: str, ov: dict) -> dict:
    a, _, c, _, e, f = ov["transform"]
    h, w = ov["shape"]
    res = round(a, 3)
    return {
        "href": f"./overview-{layer}.tif",
        "type": COG,
        "roles": ["overview", "visual"] if layer == "height" else ["overview"],
        "title": f"Overview: {VIEWS[layer].lower()}, about 306 m (built by this mirror)",
        "description": (
            (f"Every {layer} tile read once from its 1125 px internal overview (about "
             f"296 m), mosaicked, warped to Web Mercator at zoom {ov['zoom']} ({res} m "
             "pixels) with average resampling over valid pixels, then binned")
            if layer != "relsd" else
            ("The sd overview's zoom-9 values divided by the height overview's, in whole "
             "percent, where the height is 1 m or more (transparent elsewhere), then binned")
        ) + (" to the legend's colours (8-bit RGBA, alpha 0 where there is no data). A "
             "picture for maps; the values are in the tiles. Built by "
             "`tools/make_overview.py`."),
        "start_datetime": START,
        "end_datetime": END,
        "file:size": ov["size"],
        "file:checksum": multihash(ov["sha256"]),
        "proj:code": "EPSG:3857",
        "proj:shape": [h, w],
        "proj:transform": [a, 0, c, 0, e, f],
        "raster:sampling": "area",
        "bands": [{"name": n, "data_type": "uint8", "description": d} for n, d in (
            ("red", "Red of the bin colour"), ("green", "Green of the bin colour"),
            ("blue", "Blue of the bin colour"),
            ("alpha", "255 where the layer has a value, 0 where it has no data"))],
    }


def style_for(layer: str) -> dict:
    return {
        "version": 8,
        "name": VIEWS[layer],
        "metadata": {
            "description": (
                f"{VIEWS[layer]} from the collection's RGBA overview COG, in the "
                "legend's bins; no data is transparent. The overview is the low-zoom tier, "
                "to zoom 9 (about 306 m). " + (
                    "Above it the 10 m pixels are the items' COGs: each item page draws its "
                    "tile with the same bins (the item's `renders`), and a collection-wide "
                    "mosaic is keyed by `items.parquet`. " if layer != "relsd" else
                    "There is no 10 m tile of this ratio: compute it from an item's height "
                    "and sd assets, as the agent guide shows. ") +
                "Needs maplibre-cog-protocol for cog:// sources."),
            "portolan:legend": [{"label": b["label"], "color": b["color"]}
                                for b in legend(layer)],
        },
        "sources": {
            "basemap": {"type": "raster", "tileSize": 256,
                        "attribution": "Esri, HERE, Garmin, (c) OpenStreetMap contributors",
                        "tiles": ["https://services.arcgisonline.com/ArcGIS/rest/services/"
                                  "Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"]},
            layer: {"type": "raster", "tileSize": 256,
                    "url": f"cog://{PUBLIC}/{CID}/overview-{layer}.tif",
                    "attribution": ATTRIBUTION},
        },
        "layers": [
            {"id": "basemap", "type": "raster", "source": "basemap"},
            {"id": layer, "type": "raster", "source": layer,
             "paint": {"raster-resampling": "nearest"}},
        ],
    }


def collection_for(state: dict, cdir: Path, bbox: list[int], macros: list[str],
                   counts: dict[str, int]) -> dict:
    assets = {
        "items": {
            "href": "./items.parquet", "type": "application/vnd.apache.parquet",
            "roles": ["collection-mirror"], "title": "Item index (stac-geoparquet)",
            "description": "Every item of this collection, one row per tile, with both "
                           "assets. Query this rather than crawling the item JSON.",
        },
    }
    for layer in VIEWS:
        ov = state.get("overviews", {}).get(layer)
        if ov:
            assets[f"overview-{layer}"] = overview_asset(layer, ov)
    for layer in VIEWS:
        assets[f"style-{layer}"] = {
            "href": f"./styles/{layer}.json", "type": "application/vnd.mapbox.style+json",
            "roles": ["style", "default"] if layer == "height" else ["style"],
            "title": VIEWS[layer],
            "description": f"MapLibre style over overview-{layer}.tif (cog:// protocol), in "
                           "the legend's bins; no data is transparent.",
        }
    if (cdir / "thumbnail.png").exists():
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png", "roles": ["thumbnail"],
            "title": "Thumbnail",
            "description": f"{text.THUMB_PLACE}: the height overview over Esri World Light "
                           "Gray. Rendered by tools/make_thumbnail.py.",
            **hosted_file(cdir / "thumbnail.png"),
        }
    for name, title in (("README.txt", "The producer's README.txt (copy)"),
                        ("LICENSE.txt", "The producer's LICENSE.txt (copy)")):
        path = cdir / "producer" / name
        if path.exists():
            assets[f"producer-{name.split('.')[0].lower()}"] = {
                "href": f"./producer/{name}", "type": "text/plain", "roles": ["metadata"],
                "title": title,
                "description": f"Copied unchanged from the libdrive share ({SHARE}), which "
                               "sends no CORS headers.",
                **hosted_file(path),
            }
    links = [
        {"rel": "root", "href": "../catalog.json", "type": "application/json",
         "title": ROOT_TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json",
         "title": ROOT_TITLE},
        *doc_links("Collection README", "Collection agent guide"),
        {"rel": "license", "href": LICENSE_URL, "type": "text/html", "title": LICENSE_TITLE},
        {"rel": "via", "href": RECORD, "type": "text/html",
         "title": "The dataset record in the ETH Research Collection"},
        {"rel": "via", "href": SHARE, "type": "text/html",
         "title": "The producer's libdrive share (3deg_cogs/, README, LICENSE; no CORS)"},
        {"rel": "cite-as", "href": f"https://doi.org/{PAPER_DOI}", "type": "text/html",
         "title": "Lang et al. (2023), Nature Ecology & Evolution"},
        {"rel": "about", "href": PROJECT, "type": "text/html",
         "title": "The producer's project page"},
        {"rel": "related", "href": f"{COPY_HTTPS}/canopy-height-2020/stac-collection.json",
         "type": "application/json",
         "title": "The Boettiger Lab's STAC collection of its copy (tiles, VRTs, H3 means)"},
        {"rel": "related", "href": COPY_ISSUE, "type": "text/html",
         "title": "The Boettiger Lab's ingest record for its copy"},
    ]
    for m in macros:
        links.append({"rel": "child", "href": f"./{m.lower()}/catalog.json",
                      "type": "application/json", "title": f"Macrotile {m} ({counts[m]} tiles)"})
    links += nav_links(f"{CID}/collection.json")
    return {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA, EXT["item_assets"], EXT["file"], EXT["proj"],
                            EXT["raster"], EXT["render"], EXT["sci"], EXT["contacts"]],
        "id": CID,
        "title": TITLE,
        "description": text.collection_description(state),
        "keywords": ["canopy height", "vegetation structure", "forest", "GEDI", "Sentinel-2",
                     "deep learning", "uncertainty", "10 m", "global", "2020", "ETH Zurich"],
        "license": "CC-BY-4.0",
        "providers": [
            {"name": "EcoVision Lab, ETH Zurich (Lang, Jetz, Schindler and Wegner)",
             "roles": ["producer", "licensor"], "url": PROJECT,
             "description": "Made the map from Sentinel-2 images and GEDI lidar, and publishes "
                            "it in the ETH Research Collection under CC BY 4.0."},
            {"name": "Boettiger Lab, UC Berkeley", "roles": ["processor"], "url": COPY_REPO,
             "description": "Copied the producer's tiles unchanged to the National Research "
                            "Platform's S3 endpoint (bucket public-land-cover), with a sha256 "
                            "manifest. The items link that copy, because the producer's share "
                            "sends no CORS headers."},
            {"name": "Portolan Mirrors", "roles": ["host"], "url": HOSTING, "email": CONTACT,
             "description": "Maintains this catalog's STAC items, item index, overviews, "
                            "styles and documentation, and checks the copy against the "
                            "producer's share on every sync."},
        ],
        "contacts": [{"name": "Portolan Mirrors", "organization": "Portolan Mirrors",
                      "roles": ["maintainer"], "emails": [{"value": CONTACT}]}],
        "extent": {"spatial": {"bbox": [bbox]}, "temporal": {"interval": [[START, END]]}},
        "updated": state["synced"],
        "sci:doi": DOI,
        "sci:citation": DATA_CITATION,
        "sci:publications": [{"doi": PAPER_DOI, "citation": CITATION}],
        "summaries": {"proj:code": ["EPSG:4326"], "gsd": [10]},
        "renders": renders(),
        "item_assets": {layer: {
            "type": COG, "roles": ["data", "visual"] if layer == "height" else ["data"],
            "title": LAYER[layer]["title"],
            "bands": [{"name": LAYER[layer]["band"], "data_type": "uint8", "nodata": NODATA,
                       "unit": "m"}]} for layer in LAYERS},
        "links": links,
        "assets": assets,
    }


# ---------------------------------------------------------------- subcatalogs

def group_catalog(path: list[str], tiles: list[str], children: list[tuple[str, int]] | None,
                  updated: str) -> dict:
    up = "../" * len(path)
    name = path[-1]
    size = MACRO if len(path) == 1 else BLOCK
    kind = "macrotile" if len(path) == 1 else "block"
    rel_json = "/".join([CID, *(p.lower() for p in path), "catalog.json"])
    if children is not None:
        members = [{"rel": "child", "href": f"./{c.lower()}/catalog.json",
                    "type": "application/json", "title": f"Block {c} ({n} tiles)"}
                   for c, n in children]
    else:
        members = [{"rel": "item", "href": f"./{t}/{t}.json", "type": "application/geo+json",
                    "title": t} for t in tiles]
    parent = ("../collection.json", TITLE) if len(path) == 1 else \
        ("../catalog.json", f"Macrotile {path[0]}")
    lon, lat = tile_origin(name)
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": "-".join([CID, *(p.lower() for p in path)]),
        "title": f"Canopy height 2020, {kind} {name}",
        "updated": updated,
        "description": (f"The {len(tiles)} tiles of the map in the {size} x {size} degree "
                        f"{kind} {name} (longitude {lon} to {lon + size}, latitude {lat} to "
                        f"{lat + size}). Read the [agent guide](AGENTS.md) before you query."),
        "links": [
            {"rel": "root", "href": up + "../catalog.json", "type": "application/json",
             "title": ROOT_TITLE},
            {"rel": "parent", "href": parent[0], "type": "application/json",
             "title": parent[1]},
            *doc_links(),
            *members,
            *nav_links(rel_json),
        ],
    }


# ---------------------------------------------------------------- root

def root_catalog(state: dict) -> dict:
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": ROOT_ID,
        "title": ROOT_TITLE,
        "description": text.root_description(state),
        "updated": state["synced"],
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json",
             "title": ROOT_TITLE},
            {"rel": "self", "href": f"{PUBLIC}/catalog.json", "type": "application/json"},
            *doc_links("Catalog README", "Catalog agent guide"),
            {"rel": "icon", "href": "./_assets/icon.png", "type": "image/png",
             "title": "Catalog icon (a canopy profile in the legend's colours)"},
            {"rel": "child", "href": f"./{CID}/collection.json", "type": "application/json",
             "title": TITLE},
            *nav_links("catalog.json"),
        ],
    }


# ---------------------------------------------------------------- build

def absolute_links(item: dict, rel_path: str) -> dict:
    """A copy of ``item`` for items.parquet, every link absolute, plus self:
    a parquet row has no folder to resolve a relative link against."""
    base = f"{PUBLIC}/{rel_path}"
    row = dict(item)
    row["links"] = [{"rel": "self", "href": base, "type": "application/geo+json"}] + [
        dict(link, href=urllib.parse.urljoin(base, link["href"])) for link in item["links"]]
    return row


def download_published() -> None:
    data = urllib.request.urlopen(f"{PUBLIC}/sync/state.json", timeout=120).read()
    import json
    state = json.loads(data)
    if not (isinstance(state, dict) and len(state.get("tiles", {})) > 0 and state.get("synced")):
        raise SystemExit("the published sync/state.json is not a usable state; "
                         "the local state is unchanged")
    write_json(STATE, state)


def build(from_published: bool = False) -> None:
    import rustac

    if from_published:
        download_published()
    state = read_json(STATE)
    tiles = state["tiles"]
    missing = [t for t, v in tiles.items()
               if set(v) != set(LAYERS) or not all(v[layer].get("sha256") for layer in LAYERS)]
    if missing:
        raise SystemExit(f"{len(missing)} tiles lack a layer or a sha256, e.g. {missing[:3]}")
    stale = [layer for layer, ov in state.get("overviews", {}).items()
             if ov.get("palette") != digest(layer)]
    if stale:
        raise SystemExit(f"the {', '.join(stale)} overviews were drawn with other bins than "
                         "tools/palette.py; rerun tools/make_overview.py colour (or a forced "
                         "sync) so the overviews match the legends")
    cdir = CATALOG / CID
    for sub in cdir.glob("[ns][0-9][0-9][ew][0-9][0-9][0-9]"):
        shutil.rmtree(sub)
    origins = [tile_origin(t) for t in tiles]
    bbox = [min(o[0] for o in origins), min(o[1] for o in origins),
            max(o[0] for o in origins) + 3, max(o[1] for o in origins) + 3]
    macros = sorted({macrotile(t) for t in tiles}, key=order)
    counts = {m: sum(1 for t in tiles if macrotile(t) == m) for m in macros}
    items = []
    for macro in macros:
        mtiles = sorted((t for t in tiles if macrotile(t) == macro), key=order)
        blocks = sorted({block(t) for t in mtiles}, key=order)
        mdir = cdir / macro.lower()
        bcounts = [(b, sum(1 for t in mtiles if block(t) == b)) for b in blocks]
        dump(mdir / "catalog.json", group_catalog([macro], mtiles, bcounts, state["synced"]))
        for name, body in zip(("README.md", "AGENTS.md"), text.group_docs([macro], mtiles)):
            write_text(mdir / name, body)
        for b in blocks:
            btiles = [t for t in mtiles if block(t) == b]
            bdir = mdir / b.lower()
            dump(bdir / "catalog.json", group_catalog([macro, b], btiles, None, state["synced"]))
            for name, body in zip(("README.md", "AGENTS.md"), text.group_docs([macro, b], btiles)):
                write_text(bdir / name, body)
            for t in btiles:
                item = item_for(t, tiles[t], macro, b)
                dump(bdir / t / f"{t}.json", item, compact=True)
                items.append(absolute_links(item, "/".join(
                    [CID, macro.lower(), b.lower(), t, f"{t}.json"])))
    if len(items) != len(tiles):
        raise SystemExit(f"{len(items)} items for {len(tiles)} tiles")
    rustac.write_sync(str(cdir / "items.parquet"), items)
    for layer in VIEWS:
        dump(cdir / "styles" / f"{layer}.json", style_for(layer))
    producer = cdir / "producer"
    for name in ("README.txt", "LICENSE.txt"):
        src = Path(__file__).resolve().parent / "producer" / name
        if src.exists():
            producer.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, producer / name)
    write_text(cdir / "README.md", text.collection_readme(
        state, index_bytes=(cdir / "items.parquet").stat().st_size))
    write_text(cdir / "AGENTS.md", text.collection_agents(state))
    coll = collection_for(state, cdir, bbox, macros, counts)
    coll["assets"]["items"].update(hosted_file(cdir / "items.parquet"))
    for layer in VIEWS:
        coll["assets"][f"style-{layer}"].update(hosted_file(cdir / "styles" / f"{layer}.json"))
    dump(cdir / "collection.json", coll)
    dump(CATALOG / "catalog.json", root_catalog(state))
    write_text(CATALOG / "README.md", text.root_readme(state))
    write_text(CATALOG / "AGENTS.md", text.root_agents(state))
    print(f"{CID}: {len(items)} items in {len(macros)} macrotiles", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true",
                    help="download sync/state.json from the bucket first")
    args = ap.parse_args()
    build(args.from_published)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
