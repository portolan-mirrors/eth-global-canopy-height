"""Constants and small helpers shared by the tools in this repository."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
WORK = ROOT / "work"
STATE = WORK / "state" / "tiles.json"

SLUG = "eth-global-canopy-height"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
CONTACT = "nissim@radiant.earth"

# The producer's release: the ETH Research Collection record and its libdrive
# share (Nextcloud; a public link, no account). The share sends no CORS headers.
DOI = "10.3929/ethz-b-000609802"
RECORD = f"https://doi.org/{DOI}"
PAPER_DOI = "10.1038/s41559-023-02206-6"
PROJECT = "https://langnico.github.io/globalcanopyheight/"
SHARE_TOKEN = "cO8or7iOe5dT2Rt"
SHARE = f"https://libdrive.ethz.ch/index.php/s/{SHARE_TOKEN}"
WEBDAV = "https://libdrive.ethz.ch/public.php/webdav"

# The Boettiger Lab's byte-for-byte copy of the producer's tiles, on the
# National Research Platform's Ceph S3 (anonymous reads, CORS, range GETs).
COPY_ENDPOINT = "https://s3-west.nrp-nautilus.io"
COPY_BUCKET = "public-land-cover"
COPY_PREFIX = "canopy-height-2020"
COPY_HTTPS = f"{COPY_ENDPOINT}/{COPY_BUCKET}"
COPY_MANIFEST_PREFIX = "raw/canopy-height-2020/manifest/"
COPY_REPO = "https://github.com/boettiger-lab/data-workflows"
COPY_ISSUE = "https://github.com/boettiger-lab/data-workflows/issues/440"

LAYERS = ("height", "sd")
TILE_RE = re.compile(
    r"^ETH_GlobalCanopyHeight_10m_2020_(?P<tile>[NS]\d{2}[EW]\d{3})_Map(?P<sd>_SD)?\.tif$")
TILE_COUNT = 2651          # per layer, per the producer's README.txt
TILE_PX = 36000
PIXEL = 1 / 12000          # degrees
NODATA = 255

COG = "image/tiff; application=geotiff; profile=cloud-optimized"
PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"


def file_name(tile: str, layer: str) -> str:
    return f"ETH_GlobalCanopyHeight_10m_2020_{tile}_Map{'_SD' if layer == 'sd' else ''}.tif"


def copy_key(tile: str, layer: str) -> str:
    return f"{COPY_PREFIX}/{layer}/tiles/{file_name(tile, layer)}"


def tile_origin(tile: str) -> tuple[int, int]:
    """South-west corner (lon, lat) of a tile name such as N00E009."""
    lat = int(tile[1:3]) * (1 if tile[0] == "N" else -1)
    lon = int(tile[4:7]) * (1 if tile[3] == "E" else -1)
    return lon, lat


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def multihash(sha256_hex: str) -> str:
    return "1220" + sha256_hex


def md5_multihash(md5_hex: str) -> str:
    return "d50110" + md5_hex


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    tmp.replace(path)


def read_json(path: Path):
    return json.loads(path.read_text())
