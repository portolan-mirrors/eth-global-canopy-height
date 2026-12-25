"""Refuse to publish a catalog tree that is not complete and self-consistent.

tools/publish.py calls ``problems()`` before any upload, dry run included:

* the root is this catalog, not the template placeholder, and no
  ``TODO(setup)`` survives in the root documents;
* the collection declares its item index, both overviews and both styles,
  and items.parquet is on disk;
* every hosted file the collection declares that is on disk has the size and
  sha256 the collection declares (a stale overview or index is refused);
* a hosted file on disk that no asset declares is refused.

A tree built from the published state (CI) has no local overviews. That is
fine: nothing is uploaded for them, and the published files are the ones the
state describes.

    python tools/preflight.py      # prints the problems, exits 1 if any
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CATALOG, multihash, sha256_file  # noqa: E402

CID = "canopy-height-2020"
REQUIRED = ("items", "overview-height", "overview-sd", "overview-relsd", "style-height",
            "style-sd", "style-relsd")
HOSTED_SUFFIXES = (".tif", ".parquet", ".png", ".txt")


def problems(base: Path = CATALOG) -> list[str]:
    out = []
    root_path = base / "catalog.json"
    if not root_path.exists():
        return [f"{root_path} is missing; build the tree first"]
    root = json.loads(root_path.read_text())
    if root.get("id") == "example-catalog":
        out.append("the root catalog is the template placeholder")
    for name in ("catalog.json", "README.md", "AGENTS.md"):
        path = base / name
        if path.exists() and "TODO(setup)" in path.read_text():
            out.append(f"{name} still holds TODO(setup)")
    if not (base / "_assets" / "icon.png").exists():
        out.append("_assets/icon.png is missing; run tools/icon.py")
    cpath = base / CID / "collection.json"
    if not cpath.exists():
        return out + [f"{cpath} is missing; build the tree first"]
    coll = json.loads(cpath.read_text())
    assets = coll.get("assets", {})
    for key in REQUIRED:
        if key not in assets:
            out.append(f"{CID}: no {key} asset; build the overviews and the tree")
    if not (cpath.parent / "items.parquet").exists():
        out.append(f"{CID}: items.parquet is missing; build the tree first")
    declared = set()
    for key, asset in assets.items():
        href = asset.get("href", "")
        if "://" in href:
            continue
        local = (cpath.parent / href).resolve()
        declared.add(local)
        if not local.is_file():
            continue
        size = local.stat().st_size
        if asset.get("file:size") != size:
            out.append(f"{CID}: {href} is {size} bytes, the collection declares "
                       f"{asset.get('file:size')}")
        elif asset.get("file:checksum") != multihash(sha256_file(local)):
            out.append(f"{CID}: {href} does not match its declared file:checksum")
    for path in sorted(cpath.parent.rglob("*")):
        if path.suffix in HOSTED_SUFFIXES and path.resolve() not in declared:
            out.append(f"{CID}: {path.relative_to(cpath.parent)} is on disk but no asset "
                       "declares it")
    return out


def main() -> int:
    found = problems()
    for p in found:
        print(f"FAIL {p}")
    if not found:
        print("preflight ok")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
