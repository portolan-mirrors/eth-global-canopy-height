#!/usr/bin/env python3
"""The sync's guards, with the network replaced by fixtures.

* upstream.build_state refuses a copy that lacks a tile, has a different
  size, holds an extra tile, or has no manifest sha256 for a tile, and
  accepts a copy that matches the share.
* sync.main does nothing (changed=false, no rebuild) when the share's signal
  and the copy's listing match the state, and reports changed=true without
  rebuilding under --check-only when either differs.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import common  # noqa: E402
import sync  # noqa: E402
import upstream  # noqa: E402

failures = []
TILES = ["N00E009", "S03E009"]


def fixture(n_tiles: int = 2):
    tiles = TILES[:n_tiles]
    share = {common.file_name(t, layer): {"size": 100 + i, "last_modified": "2022-01-20T00:00:00Z",
                                         "etag": "x", "folder": False}
             for i, (t, layer) in enumerate((t, layer) for t in tiles for layer in common.LAYERS)}
    copy = {common.copy_key(t, layer): {"size": share[common.file_name(t, layer)]["size"],
                                        "etag": "0" * 32, "last_modified": "2026-10-29T00:00:00Z"}
            for t in tiles for layer in common.LAYERS}
    manifest = {k: "a" * 64 for k in copy}
    return share, copy, manifest


def run_build(share, copy, manifest):
    upstream.producer_listing = lambda: {"signal": {"etag": "e", "bytes": 1}, "files": {},
                                         "tiles": share}
    upstream.copy_listing = lambda: copy
    upstream.copy_manifest = lambda: manifest
    upstream.producer_docs = lambda: {"README.txt": "b" * 64, "LICENSE.txt": "c" * 64}
    return upstream.build_state()


old_count = common.TILE_COUNT
upstream.TILE_COUNT = 2
share, copy, manifest = fixture()
try:
    state = run_build(share, copy, manifest)
    if sorted(state["tiles"]) != TILES or "md5" not in state["tiles"]["N00E009"]["height"]:
        failures.append("a matching copy did not give a state with both tiles and their MD5s")
except SystemExit as exc:
    failures.append(f"a matching copy was refused: {exc}")

cases = {}
s, c, m = fixture()
del c[common.copy_key("N00E009", "sd")]
cases["a tile missing from the copy"] = (s, c, m)
s, c, m = fixture()
c[common.copy_key("N00E009", "height")]["size"] += 1
cases["a size that differs"] = (s, c, m)
s, c, m = fixture()
c["canopy-height-2020/height/tiles/ETH_GlobalCanopyHeight_10m_2020_N81E000_Map.tif"] = \
    {"size": 1, "etag": "y", "last_modified": "2026-10-29T00:00:00Z"}
cases["an extra tile in the copy"] = (s, c, m)
s, c, m = fixture()
del m[common.copy_key("S03E009", "height")]
cases["a tile with no manifest sha256"] = (s, c, m)
for name, args in cases.items():
    try:
        run_build(*args)
        failures.append(f"{name} was accepted")
    except SystemExit:
        pass
upstream.TILE_COUNT = old_count

# sync.main against a fixed state.
state = {"producer": {"signal": {"etag": "e", "bytes": 1}}, "copy": {"digest": "d"}}
ran = []
sync.run = lambda *a: ran.append(a)
sync.published_state = lambda: state


def main_with(signal, digest, argv):
    upstream.producer_signal = lambda: signal
    upstream.listing_digest = lambda listing: digest
    upstream.copy_listing = lambda: {}
    with tempfile.NamedTemporaryFile("r", delete=False) as out:
        os.environ["GITHUB_OUTPUT"] = out.name
        sys.argv = ["sync.py", *argv]
        sync.main()
        return Path(out.name).read_text()


if main_with({"etag": "e", "bytes": 1}, "d", []) != "changed=false\n" or ran:
    failures.append("an unchanged share and copy did not give changed=false with no rebuild")
if main_with({"etag": "f", "bytes": 1}, "d", ["--check-only"]) != "changed=true\n" or ran:
    failures.append("a changed share under --check-only did not give changed=true alone")
if main_with({"etag": "e", "bytes": 1}, "z", ["--check-only"]) != "changed=true\n" or ran:
    failures.append("a changed copy listing under --check-only did not give changed=true")

if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    raise SystemExit(1)
print("sync guards hold")
