#!/usr/bin/env python3
"""The generated tree is complete and matches the state.

* Every collection that has items has an items.parquet registered as a
  collection-mirror asset, with the stac-geoparquet columns (brief item 13).
  A collection with no items (a single-file collection, PORTO-CORE-017) is
  exempt; this catalog has none, so the exemption is tested on a fixture.
* The item files, the subcatalogs' item links, the parquet rows and the
  state's tiles are the same set of ids.
* Every item has a height and an sd asset whose size and sha256 are the
  state's, and the collection declares the three overviews and styles.
* No subcatalog lists 20 or more items (PTL-CAT-001).

Run after tools/build_catalog.py.
"""
import json
import sys
import tempfile
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from common import CATALOG, STATE  # noqa: E402

REQUIRED = {"id", "stac_version", "assets", "bbox", "geometry", "collection"}


def item_files(cdir: Path) -> list[Path]:
    return sorted(p for p in cdir.rglob("*.json") if p.stem == p.parent.name and p.parent != cdir)


def parquet_problems(cdir: Path, coll: dict) -> list[str]:
    """Item 13: a collection with items needs its stac-geoparquet mirror."""
    if not item_files(cdir):
        return []
    parquet = cdir / "items.parquet"
    if not parquet.exists():
        return [f"{coll['id']}: has items but no items.parquet"]
    out = []
    if coll.get("assets", {}).get("items", {}).get("roles") != ["collection-mirror"]:
        out.append(f"{coll['id']}: items.parquet is not a collection-mirror asset")
    missing = REQUIRED - set(pq.read_schema(parquet).names)
    if missing:
        out.append(f"{coll['id']}: items.parquet lacks {sorted(missing)}")
    return out


def fixture_check() -> list[str]:
    """The exemption and the failure both hold on throwaway trees."""
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        single = Path(tmp) / "single"
        single.mkdir()
        if parquet_problems(single, {"id": "single", "assets": {"data": {}}}):
            out.append("a single-file collection (no items) was not exempt")
        multi = Path(tmp) / "multi"
        (multi / "a").mkdir(parents=True)
        (multi / "a" / "a.json").write_text("{}")
        if not parquet_problems(multi, {"id": "multi", "assets": {}}):
            out.append("a collection with items and no items.parquet passed")
    return out


failures = fixture_check()
state = json.loads(STATE.read_text())
root = json.loads((CATALOG / "catalog.json").read_text())
for href in [link["href"] for link in root["links"] if link["rel"] == "child"]:
    cpath = (CATALOG / href).resolve()
    cdir = cpath.parent
    coll = json.loads(cpath.read_text())
    failures += parquet_problems(cdir, coll)
    for key in ("overview-height", "overview-sd", "overview-relsd", "style-height", "style-sd",
                "style-relsd", "items"):
        if key not in coll["assets"]:
            failures.append(f"{coll['id']}: no {key} asset")
    files = item_files(cdir)
    file_ids = sorted(p.stem for p in files)
    linked = []
    for sub in cdir.rglob("catalog.json"):
        links = [link for link in json.loads(sub.read_text())["links"] if link["rel"] == "item"]
        if len(links) >= 20:
            failures.append(f"{sub.relative_to(CATALOG)} lists {len(links)} items")
        linked += [(sub.parent / link["href"]).resolve().stem for link in links]
    rows = pq.read_table(cdir / "items.parquet", columns=["id"]).column("id").to_pylist()
    tiles = sorted(state["tiles"])
    for name, ids in (("item files", file_ids), ("item links", sorted(linked)),
                      ("parquet rows", sorted(rows))):
        if ids != tiles:
            failures.append(f"{coll['id']}: {name} ({len(ids)}) differ from the state's "
                            f"{len(tiles)} tiles")
    for path in files:
        item = json.loads(path.read_text())
        meta = state["tiles"][item["id"]]
        for layer in ("height", "sd"):
            asset = item["assets"].get(layer)
            if not asset:
                failures.append(f"{item['id']}: no {layer} asset")
            elif (asset["file:size"] != meta[layer]["size"]
                  or asset["file:checksum"] != "1220" + meta[layer]["sha256"]):
                failures.append(f"{item['id']}: {layer} size or checksum differs from the state")
        if len(failures) > 20:
            break

if failures:
    print("\n".join(f"FAIL {f}" for f in failures[:40]))
    raise SystemExit(1)
print(f"generated tree matches the state: {len(state['tiles'])} items")
