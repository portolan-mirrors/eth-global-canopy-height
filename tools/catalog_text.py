"""The prose of the catalog: descriptions, READMEs and agent guides.

Every claim here is one of three kinds, and says which:
* quoted from the producer's README.txt or LICENSE.txt (work/sources/), or
  from Lang et al. (2023), open access under CC BY 4.0 (PMC10627820, text in
  work/sources/lang2023-pmc10627820.txt);
* measured by this repository's tools, with the tool named;
* a recipe that tests/test_doc_queries.py runs.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CATALOG, COPY_HTTPS, COPY_ISSUE, COPY_REPO, DOI, HOSTING, LAYERS,  # noqa: E402
                    PAPER_DOI, PROJECT, PUBLIC, RECORD, REPO, SHARE, file_name, tile_origin)
from palette import BINS  # noqa: E402

CID = "canopy-height-2020"
ITEMS = f"{PUBLIC}/{CID}/items.parquet"
BROWSER_ROOT = ("https://browser.portolan-sdi.org/#/external/"
                + f"{PUBLIC}/catalog.json".removeprefix("https://"))
THUMB_PLACE = "The Pacific Northwest: the Cascades and the Olympic Peninsula, United States"
# The worked example: Lope National Park, Gabon, which the paper names as the
# airborne lidar region with the tallest average canopy (36.2 m).
EX_LON, EX_LAT, EX_TILE = 11.6, -0.2, "S03E009"
PAPER = f"https://doi.org/{PAPER_DOI}"
PMC = "https://pmc.ncbi.nlm.nih.gov/articles/PMC10627820/"


def nav_line(rel_json: str) -> str:
    browser = ("https://browser.portolan-sdi.org/#/external/"
               + f"{PUBLIC}/{rel_json}".removeprefix("https://"))
    return (f"[Open in data browser]({browser}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def gb(n: int) -> str:
    return f"{n / 1e9:,.1f} GB"


def totals(state: dict) -> dict[str, int]:
    return {layer: sum(t[layer]["size"] for t in state["tiles"].values()) for layer in LAYERS}


def legend_table(layer: str) -> str:
    unit = "%" if layer == "relsd" else "m"
    rows = [f"| Value ({unit}) | Colour | Label |", "|---|---|---|"]
    for lo, hi, colour, label in BINS[layer]:
        top = "254" if hi == 255 else str(hi - 1)
        values = str(lo) if top == str(lo) else f"{lo} to {top}"
        rows.append(f"| {values} | `{colour}` | {label} |")
    if layer == "relsd":
        rows.append("| none | transparent | height under 1 m, or no data |")
    else:
        rows.append("| 255 | transparent | no data (masked or not mapped) |")
    return "\n".join(rows)


def share(hist: dict[str, int], lo: int, hi: int) -> float:
    total = sum(hist.values())
    return 100 * sum(c for v, c in hist.items() if lo <= int(v) < hi) / total


# ---------------------------------------------------------------- root

def root_description(state: dict) -> str:
    return (
        "A Portolan catalog of the [ETH Global Canopy Height 2020]({p}) map: canopy top "
        "height at 10 m for the land surface, made by the EcoVision Lab at ETH Zurich from "
        "Sentinel-2 images and GEDI lidar, with a per-pixel predictive standard deviation. "
        "One collection of {n:,} items, one per 3 x 3 degree tile, each with a height and a "
        "standard deviation cloud-optimized GeoTIFF that browsers can read. Read the "
        "[agent guide](AGENTS.md) before you query.").format(p=PROJECT, n=len(state["tiles"]))


def root_readme(state: dict) -> str:
    t = totals(state)
    return "\n".join([
        "# ETH Global Canopy Height 2020",
        "",
        nav_line("catalog.json"),
        "",
        root_description(state).replace("Read the [agent guide](AGENTS.md) before you query.",
                                        ""),
        "",
        "| Collection | Items | Height tiles | Standard deviation tiles |",
        "|---|---:|---:|---:|",
        f"| [{CID}]({CID}/README.md) | {len(state['tiles']):,} | {gb(t['height'])} | "
        f"{gb(t['sd'])} |",
        "",
        "## Where the bytes are",
        "",
        f"The producer publishes the tiles on an ETH Zurich [libdrive share]({SHARE}), linked "
        f"from the dataset record [{DOI}]({RECORD}). That share answers range requests but "
        "sends no CORS headers, so a browser cannot read it. The items link instead the "
        f"[Boettiger Lab]({COPY_REPO})'s copy of the same files on the National Research "
        f"Platform's S3 endpoint (`{COPY_HTTPS}/`), which sends CORS headers and answers "
        "range requests. This catalog does not copy the tiles again. On every sync, "
        "`tools/upstream.py` checks that the copy holds every file of the share at the same "
        "size, and `tools/verify_sample.py` hashed a sample of tiles from both hosts (see "
        f"the [collection README]({CID}/README.md)).",
        "",
        "This catalog hosts the metadata, the item index, three overview COGs, the styles and "
        "the thumbnail on Source Cooperative.",
        "",
        "## License and citation",
        "",
        "The producer's LICENSE.txt: \"The ETH Global Canopy Height 2020 product is provided "
        "free of charge, without restriction of use. For the full license information see "
        "the Creative Commons Attribution 4.0 International License\". It asks that "
        "\"Publications, models and data products that make use of these datasets must "
        "include proper acknowledgement, including citing the datasets and the journal "
        "article\".",
        "",
        f"- Article: Lang, N., Jetz, W., Schindler, K., & Wegner, J. D. (2023). A "
        f"high-resolution canopy height model of the Earth. Nature Ecology & Evolution, "
        f"7(11), 1778-1789. [{PAPER_DOI}]({PAPER})",
        f"- Data: Lang, N., Schindler, K., & Wegner, J. D. (2022). "
        f"ETH_GlobalCanopyHeight_10m_2020_version1. ETH Zurich. [{DOI}]({RECORD})",
        "",
        "## Maintainer",
        "",
        f"Portolan Mirrors, nissim@radiant.earth. The tools that build this catalog are in "
        f"[{REPO.removeprefix('https://github.com/')}]({REPO}).",
    ])


def root_agents(state: dict) -> str:
    return "\n".join([
        "# Agent guide: ETH Global Canopy Height 2020",
        "",
        "Every claim here is quoted from a named source or measured from the data. The "
        f"recipes run in this catalog's tests. The collection guide, [{CID}/AGENTS.md]"
        f"({CID}/AGENTS.md), has the columns, the quirks and more recipes.",
        "",
        "## Layout",
        "",
        f"- One collection, `{CID}`. Its items are the producer's 3 x 3 degree tiles, "
        "grouped into 60 x 60 degree macrotiles and 12 x 12 degree blocks (subcatalogs that "
        "only group).",
        "- Each item has two assets: `height` (canopy top height, m) and `sd` (predictive "
        "standard deviation, m). Both are uint8 COGs in EPSG:4326 at 1/12000 degree, with "
        "nodata 255.",
        "- `items.parquet` (stac-geoparquet) indexes every item. Query it rather than "
        "crawling the item JSON.",
        "- The asset hrefs point at the Boettiger Lab's copy on "
        f"`{COPY_HTTPS}/` (CORS, range reads), not at Source Cooperative. That copy is "
        "byte for byte the producer's files.",
        "",
        "## Find the tile for a place",
        "",
        "```sql",
        "INSTALL spatial; LOAD spatial;",
        "SELECT id, assets.height.href AS height, assets.sd.href AS sd",
        f"FROM read_parquet('{ITEMS}')",
        f"WHERE bbox.xmin <= {EX_LON} AND bbox.xmax > {EX_LON}",
        f"  AND bbox.ymin <= {EX_LAT} AND bbox.ymax > {EX_LAT};",
        "```",
        "",
        "## Read pixels with range requests",
        "",
        "Read only the window you need. GDAL fetches the COG header and the blocks that "
        "cover the window, not the whole tile.",
        "",
        "```python",
        "import rasterio",
        "from rasterio.windows import from_bounds",
        f"base = '{COPY_HTTPS}/canopy-height-2020'",
        "env = dict(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR')",
        f"lon, lat = {EX_LON}, {EX_LAT}",
        "with rasterio.Env(**env):",
        f"    for layer, name in (('height', '{file_name(EX_TILE, 'height')}'),",
        f"                        ('sd', '{file_name(EX_TILE, 'sd')}')):",
        "        with rasterio.open(f'{base}/{layer}/tiles/{name}') as src:",
        "            w = from_bounds(lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01, src.transform)",
        "            a = src.read(1, window=w, masked=True)",
        "            print(layer, a.shape, 'mean', round(float(a.mean()), 1), 'm')",
        "```",
    ])


# ---------------------------------------------------------------- collection

def collection_description(state: dict) -> str:
    return (
        "Canopy top height for 2020 at 10 m, from the EcoVision Lab at ETH Zurich ([Lang et "
        f"al. 2023]({PAPER})). A deep learning model trained on GEDI lidar heights estimates "
        "height and its predictive standard deviation from Sentinel-2 images. One item per "
        f"3 x 3 degree tile ({len(state['tiles']):,}), each with a `height` and an `sd` COG, "
        "the producer's files linked byte for byte from a copy that browsers can read. "
        "`items.parquet` indexes every tile, and three overview COGs (about 306 m) draw the "
        "height, the standard deviation and the relative uncertainty of the whole map. Read "
        "the [agent guide](AGENTS.md) before you query.")


def collection_readme(state: dict, index_bytes: int | None = None) -> str:
    t = totals(state)
    verify = state.get("verify", {})
    hist = state.get("overview_grid", {})
    lines = [
        "# Global canopy height 2020, 10 m (ETH, Lang et al. 2023)",
        "",
        nav_line(f"{CID}/collection.json"),
        "",
        collection_description(state).replace(
            " Read the [agent guide](AGENTS.md) before you query.", ""),
        "",
        "## What the map shows",
        "",
        "The map gives the height of the vegetation's top for every 10 m of land in 2020, "
        "with its own uncertainty. The paper's authors used it to find that \"only 5% of the "
        "global landmass is covered by trees taller than 30 m\", and that \"only 34% of "
        "these tall canopies are located within protected areas\". Their examples of what "
        "it shows range \"from harvesting patterns from forestry in Washington state, United "
        "States (A), through gallery forests along permanent rivers and ground water in the "
        "forest–savannah of northern Cameroon (B), to dense tropical broadleaf forest in "
        "Borneo, Malaysia (C)\". The thumbnail frames the first of these, western "
        "Washington: the patchwork of forestry plots west of the Cascades beside the tall "
        "forest of the Olympic Peninsula.",
        "",
        "## Quickstart",
        "",
        "Find the tile under a point in the index, then read the height there with range "
        "requests (the COG header and one block, not the whole tile). 255 is no data. The "
        "[agent guide](AGENTS.md) has the columns, the quirks and more recipes.",
        "",
        "```python",
        "import duckdb, numpy as np, rasterio",
        f"lon, lat = {EX_LON}, {EX_LAT}  # central Gabon",
        "[(href,)] = duckdb.sql(f\"\"\"",
        "    SELECT assets.height.href",
        f"    FROM read_parquet('{PUBLIC}/{CID}/items.parquet')",
        "    WHERE bbox.xmin <= {lon} AND bbox.xmax > {lon} AND bbox.ymin <= {lat} AND bbox.ymax > {lat}",
        "\"\"\").fetchall()",
        "with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'), rasterio.open(href) as src:",
        "    value = next(src.sample([(lon, lat)], masked=True))[0]",
        "    print(href.rsplit('/', 1)[1], 'no data' if value is np.ma.masked else f'{value} m')",
        "```",
        "",
        "## What the layers mean",
        "",
        "Quoted from [Lang et al. (2023)](" + PMC + "):",
        "",
        "- Height: \"The canopy-top height is defined as RH98, the relative height at which "
        "98% of the energy has been returned, and was derived from GEDI L1B version 1 "
        "waveforms collected between April and August in the years 2019 and 2020.\"",
        "- Images: \"For every tile and relevant orbit, the ten images with least cloud cover "
        "between May and September 2020 are selected for processing.\"",
        "- Standard deviation: Fig. 2b of the paper is the \"Predictive standard deviation of "
        "canopy-top height estimates\". Each network \"outputs not only a point estimate per "
        "pixel but also an associated variance\", and an ensemble of five networks adds the "
        "model uncertainty.",
        "- Masking: \"We apply only minimal post-processing and mask out built-up areas, snow, "
        "ice and permanent water bodies according to the ESA WorldCover classification, "
        "setting their canopy height to 'no data' (value: 255).\"",
        "",
        "## Accuracy and limits",
        "",
        "Quoted from the paper:",
        "",
        "- \"The root mean square error (RMSE) over all validation samples (without height "
        "balancing) is 6.0 m, with a bias of 1.3 m\", against held-out GEDI footprints.",
        "- \"we observe a deterioration of the uncertainty calibration for low values (<4 m "
        "standard deviation\". \"it may be advisable to re-calibrate in post-processing "
        "depending on the intended application and region of interest.\"",
        "- \"by filtering out the 20% most uncertain canopy height estimates, overall RMSE is "
        "reduced by 13% (from 6.0 m to 5.2 m)\".",
        "- \"some regions such as Alaska, Yukon (northwestern Canada) and Tibet exhibit high "
        "predictive uncertainty\".",
        "- \"misalignments caused by the geolocation uncertainty (15-20 m) of the GEDI "
        "version 1 data\" limit the effective resolution below the 10 m pixel size.",
        "",
        "## Legend",
        "",
        "Canopy top height (`height`, the default style):",
        "",
        legend_table("height"),
        "",
        "Predictive standard deviation (`sd`):",
        "",
        legend_table("sd"),
        "",
        "Relative uncertainty (`relsd`, a style of this catalog): the standard deviation as "
        "a percentage of the height, from the two overviews. The paper filters estimates by "
        "this ratio (\"the 20% of estimates with the highest relative standard deviation "
        "are removed\"). There is no 10 m tile of it; compute it from the two assets, as "
        "in the [agent guide](AGENTS.md).",
        "",
        legend_table("relsd"),
        "",
        "The item pages draw the 10 m tiles with the first two tables' bins (the `renders` "
        "of each item). The collection styles draw the overviews.",
        "",
        "## Uses, biases and uses to avoid",
        "",
        "Uses the paper names:",
        "",
        "- Carbon: \"Canopy-top height is an important indicator of biomass and the "
        "associated, global aboveground carbon stock\".",
        "- Biodiversity: canopy height models \"directly characterize habitat "
        "heterogeneity\", and \"canopy height has been ranked as a high-priority "
        "biodiversity variable to be observed from space\".",
        "- Conservation: \"canopy height and its spatial homogeneity can serve as an "
        "ecological indicator to identify forest areas with high integrity and conservation "
        "value\".",
        "",
        "Biases the paper names:",
        "",
        "- Low vegetation reads high: \"a slight overestimation of low canopy heights\" is "
        "\"the price we pay for improving the performance on tall canopies\". The paper's "
        "mitigation: \"the tendency to overestimate some of the low vegetation <5 m can also "
        "be removed by using our estimated uncertainty to filter out, for example, the 20% of "
        "validation points with the highest relative standard deviation\".",
        "- Built-up areas, snow, ice and permanent water are masked (nodata), so a sum over "
        "a region leaves them out.",
        "",
        "Uses to avoid, and why:",
        "",
        "- Change between years. The map is one year (2020). The paper's own multi-year test "
        "says \"the sensitivity of detectable changes such as annual growth might be "
        "limited by the model accuracy and remains to be evaluated\".",
        "- Single trees or gaps smaller than a few pixels. The model was trained on sparse "
        "GEDI footprints, so it \"never explicitly sees high-frequency variations of the "
        "canopy height between adjacent pixels\".",
        "- Areas in square metres straight from the tiles. The pixels are 1/12000 degree, "
        "not 10 m squares; reproject first.",
        "",
    ]
    if hist:
        h, s = hist["height"]["histogram"], hist["sd"]["histogram"]
        lines += [
            "## Measured from the overview grid",
            "",
            "`tools/make_overview.py grid` reads every tile at 1125 x 1125 pixels (the "
            "tiles' fifth internal overview, about 296 m). These are shares of pixels, not of "
            "area: a pixel of a degree grid (or of Web Mercator, for the relative "
            "uncertainty) covers less ground toward the poles, so boreal and tundra land "
            "weighs more here than on the ground. The paper's 5% of the landmass is an area "
            "share. Over the pixels with a value in that grid:",
            "",
            f"- {share(h, 0, 1):.1f}% have a height of 0 m, and {share(h, 30, 255):.1f}% "
            "have 30 m or more.",
            f"- {share(s, 0, 4):.1f}% have a standard deviation under 4 m, the range where "
            "the paper reports weaker calibration.",
        ]
        rel = state.get("overviews", {}).get("relsd", {}).get("histogram")
        if rel:
            lines.append(f"- In the zoom-9 relative uncertainty overview, "
                         f"{share(rel, 100, 255):.1f}% of the pixels with a height of 1 m or "
                         "more have a standard deviation as large as the height or larger.")
        lines += [
            "",
            "The internal overviews are the producer's, and the producer does not state how "
            "they were resampled. Use the 10 m tiles for analysis.",
            "",
        ]
    lines += [
        "## Files",
        "",
        "| Asset | Where | Size |",
        "|---|---|---:|",
        f"| `height`, one per item | Boettiger Lab copy, `{COPY_HTTPS}/canopy-height-2020/"
        f"height/tiles/` | {gb(t['height'])} in {len(state['tiles']):,} files |",
        f"| `sd`, one per item | Boettiger Lab copy, `{COPY_HTTPS}/canopy-height-2020/"
        f"sd/tiles/` | {gb(t['sd'])} in {len(state['tiles']):,} files |",
    ]
    for layer in (*LAYERS, "relsd"):
        ov = state.get("overviews", {}).get(layer)
        if ov:
            lines.append(f"| `overview-{layer}` | this catalog, `overview-{layer}.tif` | "
                         f"{ov['size'] / 1e6:,.0f} MB |")
    lines += [
        "| `items` | this catalog, `items.parquet` (one row per item) | " +
        (f"{index_bytes / 1e3:,.0f} kB |" if index_bytes else "|"),
        "",
        "## Provenance",
        "",
        f"- Producer: EcoVision Lab, ETH Zurich. Dataset record: [{DOI}]({RECORD}), "
        f"published 2022-05-04. Files: the [libdrive share]({SHARE}), folder `3deg_cogs/`, "
        "which sends no CORS headers.",
        f"- Copy that the items link: the [Boettiger Lab]({COPY_REPO}) downloaded the share "
        f"on 2026-10-29 and published the files unchanged ([ingest record]({COPY_ISSUE})). "
        "Its manifest gives the sha256 of every file, which the items carry as "
        "`file:checksum`.",
        "- Checks by this catalog: `tools/upstream.py` lists the share (WebDAV) and the copy "
        "(S3) and stops the build unless every file is in both at the same size. "
        + (f"`tools/verify_sample.py` streamed {len(verify.get('results', []))} randomly "
           f"chosen tiles from both hosts on {verify['checked'][:10]}: "
           f"{sum(r['ok'] for r in verify['results'])} of them had the same sha256 on the "
           "share, in the copy and in the manifest."
           if verify.get("results") else ""),
        "- Built by this catalog: the items, `items.parquet`, the three overviews, the styles "
        "and the thumbnail. The producer's README.txt and LICENSE.txt are copied unchanged "
        "under `producer/`.",
        "",
        "## License and citation",
        "",
        "CC BY 4.0. The producer's LICENSE.txt: \"Publications, models and data products "
        "that make use of these datasets must include proper acknowledgement, including "
        "citing the datasets and the journal article\".",
        "",
        f"- Lang, N., Jetz, W., Schindler, K., & Wegner, J. D. (2023). A high-resolution "
        f"canopy height model of the Earth. Nature Ecology & Evolution, 7(11), 1778-1789. "
        f"[{PAPER_DOI}]({PAPER})",
        f"- Lang, N., Schindler, K., & Wegner, J. D. (2022). "
        f"ETH_GlobalCanopyHeight_10m_2020_version1. ETH Zurich. [{DOI}]({RECORD})",
    ]
    return "\n".join(lines)


def collection_agents(state: dict) -> str:
    return "\n".join([
        "# Agent guide: canopy-height-2020",
        "",
        "Every claim here is quoted from the producer or the paper, or measured. Every "
        "recipe runs in this catalog's tests.",
        "",
        "## The data",
        "",
        "- Two layers per tile: `height` (canopy top height, GEDI RH98, m) and `sd` "
        "(predictive standard deviation of that height, m). Both are uint8, whole metres. "
        "255 is nodata in both (producer README.txt: \"Nodata Value: 255\").",
        "- CRS: EPSG:4326 (README.txt: \"CRS: EPSG:4326 (geographic latitude/longitude)\"). "
        "A pixel is 1/12000 degree, so it is 9.3 m wide at the equator and narrower toward "
        "the poles. Reproject before you measure areas.",
        "- Tiles: 3 x 3 degrees, 36000 x 36000 pixels, named by the south-west corner "
        f"(`{EX_TILE}` covers longitude 9 to 12, latitude -3 to 0).",
        "- The tiles cover land only; the sea has no tile. `collection.json` has the extent, "
        "and `SELECT count(*)` on the index the number of tiles.",
        "- The producer masked \"built-up areas, snow, ice and permanent water bodies\" with "
        "ESA WorldCover (paper, Methods). 0 m is a real value (no canopy), not nodata.",
        "- The paper reports weaker uncertainty calibration below 4 m standard deviation, "
        "and suggests filtering the most uncertain estimates. See the README.",
        "",
        "## Index columns (`items.parquet`)",
        "",
        "| Column | Meaning |",
        "|---|---|",
        "| `id` | Tile name, the south-west corner, such as `N00E009` |",
        "| `bbox` | Struct `xmin, ymin, xmax, ymax` in degrees |",
        "| `geometry` | Tile footprint polygon |",
        "| `assets.height.href`, `assets.sd.href` | HTTPS URLs of the two COGs |",
        "| `assets.*.file:size`, `assets.*.file:checksum` | Bytes, and sha256 as a multihash "
        "(`1220` + hex) |",
        "| `eth_gch:macrotile`, `eth_gch:block` | The subcatalogs the item sits in |",
        "| `eth_gch:copy_md5` | MD5 of each file in the copy, where the copy's ETag is one |",
        "",
        "## Recipes",
        "",
        "Tiles in a bounding box (here, Gabon):",
        "",
        "```sql",
        "SELECT id, assets.height.href AS height",
        f"FROM read_parquet('{ITEMS}')",
        "WHERE bbox.xmax > 8.7 AND bbox.xmin < 14.5 AND bbox.ymax > -3.9 AND bbox.ymin < 2.3",
        "ORDER BY id;",
        "```",
        "",
        "Bytes per layer, from the index:",
        "",
        "```sql",
        "SELECT count(*) AS tiles,",
        "       round(sum(assets.height.\"file:size\") / 1e9, 1) AS height_gb,",
        "       round(sum(assets.sd.\"file:size\") / 1e9, 1) AS sd_gb",
        f"FROM read_parquet('{ITEMS}');",
        "```",
        "",
        "Height and its uncertainty at one point, and the height without the pixels whose "
        "relative uncertainty (sd / height, the ratio of the `relsd` style) is 50% or more, "
        "with range reads of a small window. The 50% cut is this example's choice, not the "
        "producer's:",
        "",
        "```python",
        "import numpy as np, rasterio",
        "from rasterio.windows import from_bounds",
        f"base = '{COPY_HTTPS}/canopy-height-2020'",
        f"lon, lat, tile = {EX_LON}, {EX_LAT}, '{EX_TILE}'",
        "out = {}",
        "with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):",
        "    for layer, suffix in (('height', ''), ('sd', '_SD')):",
        "        url = f'{base}/{layer}/tiles/ETH_GlobalCanopyHeight_10m_2020_{tile}_Map{suffix}.tif'",
        "        with rasterio.open(url) as src:",
        "            w = from_bounds(lon - 0.02, lat - 0.02, lon + 0.02, lat + 0.02, src.transform)",
        "            out[layer] = src.read(1, window=w, masked=True).astype('float32')",
        "h, sd = out['height'], out['sd']",
        "keep = ~h.mask & (sd < 0.5 * np.maximum(h, 1))",
        "print('mean height', round(float(h.mean()), 1), 'm; mean sd', round(float(sd.mean()), 1),",
        "      'm; kept', int(keep.sum()), 'of', int((~h.mask).sum()), 'pixels;',",
        "      'mean kept height', round(float(h[keep].mean()), 1), 'm')",
        "```",
        "",
        "With the GDAL command line, one value:",
        "",
        "```bash",
        "gdallocationinfo -valonly -wgs84 \\",
        f"  /vsicurl/{COPY_HTTPS}/canopy-height-2020/height/tiles/{file_name(EX_TILE, 'height')} \\",
        f"  {EX_LON} {EX_LAT}",
        "```",
        "",
        "## Other forms of the same data",
        "",
        f"- The Boettiger Lab also publishes one VRT per layer over the copy "
        f"(`{COPY_HTTPS}/canopy-height-2020/height.vrt`, `sd.vrt`) and H3 resolution 9 cell "
        f"means; see their [STAC collection]({COPY_HTTPS}/canopy-height-2020/"
        "stac-collection.json). This catalog does not check those derived files.",
        f"- The producer's project page lists Google Earth Engine assets "
        "`users/nlang/ETH_GlobalCanopyHeight_2020_10m_v1` and "
        "`users/nlang/ETH_GlobalCanopyHeightSD_2020_10m_v1` ([project page]" f"({PROJECT})).",
    ])


# ---------------------------------------------------------------- subcatalogs

def group_docs(path: list[str], tiles: list[str]) -> tuple[str, str]:
    macro = path[0]
    rel_json = "/".join([CID, *(p.lower() for p in path), "catalog.json"])
    up = "../" * len(path)
    if len(path) == 1:
        lon, lat = tile_origin(macro)
        title = f"Canopy height 2020, macrotile {macro}"
        what = (f"The {len(tiles):,} tiles in the 60 x 60 degree macrotile {macro} "
                f"(longitude {lon} to {lon + 60}, latitude {lat} to {lat + 60}), in blocks of "
                "12 x 12 degrees.")
        where = f"\"eth_gch:macrotile\" = '{macro}'"
    else:
        b = path[1]
        lon, lat = tile_origin(b)
        title = f"Canopy height 2020, block {b}"
        what = (f"The {len(tiles):,} tiles in the 12 x 12 degree block {b} (longitude {lon} "
                f"to {lon + 12}, latitude {lat} to {lat + 12}) of macrotile {macro}.")
        where = f"\"eth_gch:block\" = '{b}'"
    readme = "\n".join([
        f"# {title}", "", nav_line(rel_json), "",
        f"{what} This subcatalog only groups items. See the [collection README]({up}README.md) "
        "for the data, the legend and the license, and this folder's "
        "[agent guide](AGENTS.md) before you query.",
    ])
    agents = "\n".join([
        f"# Agent guide: {title}", "",
        f"Do not crawl this folder. Read the collection's [agent guide]({up}AGENTS.md), and "
        "filter the index for this folder's tiles:", "",
        "```sql",
        "SELECT id, assets.height.href AS height, assets.sd.href AS sd",
        f"FROM read_parquet('{ITEMS}')",
        f"WHERE {where}",
        "ORDER BY id;",
        "```",
    ])
    return readme, agents


assert CATALOG  # the generator writes under catalog/
