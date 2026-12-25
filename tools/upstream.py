"""List the producer's release and the copy the catalog links, and check that
they hold the same tiles.

Three listings, all anonymous and cheap:

* the producer's libdrive share, by WebDAV PROPFIND (two requests): the name,
  size and modification time of every file;
* the Boettiger Lab's copy on the NRP S3 endpoint, by ListObjectsV2 (six
  pages): key, size, ETag and LastModified of every tile;
* the copy's own manifest TSVs (33 small files), which give the sha256 that
  the Boettiger Lab computed for every tile when it downloaded it;
* the producer's README.txt and LICENSE.txt (two small files), which must
  match the copies in tools/producer/ that the catalog republishes.

The state is written only when the copy holds every producer tile at the
producer's size and the manifest gives a sha256 for each. Any difference stops
the run with the list of tiles that differ, so the catalog never describes a
copy that does not match the release.

    python tools/upstream.py            # write work/state/tiles.json
    python tools/upstream.py --check    # compare with the state, write nothing
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (COPY_BUCKET, COPY_ENDPOINT, COPY_HTTPS, COPY_MANIFEST_PREFIX,  # noqa: E402
                    COPY_PREFIX, LAYERS, ROOT, SHARE_TOKEN, STATE, TILE_COUNT, TILE_RE, WEBDAV,
                    copy_key, read_json, write_json)

PRODUCER_DIR = ROOT / "tools" / "producer"

DAV = {"d": "DAV:"}
UA = "portolan-mirrors-eth-global-canopy-height/1.0"
# The producer's host is a university file share: one request at a time,
# with a pause between them.
PAUSE = 1.5


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def http(url: str, method: str = "GET", headers: dict | None = None, timeout: int = 300,
         attempts: int = 5) -> bytes:
    for attempt in range(attempts):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": UA,
                                                                   **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == attempts - 1 or (isinstance(exc, urllib.error.HTTPError)
                                           and exc.code < 500 and exc.code != 429):
                raise
            time.sleep(10 * 2 ** attempt)
    raise AssertionError("unreachable")


def propfind(path: str, depth: int) -> dict[str, dict]:
    """WebDAV PROPFIND on the public share; {path: {size, etag, last_modified}}."""
    auth = b64encode(f"{SHARE_TOKEN}:".encode()).decode()
    body = http(f"{WEBDAV}/{path}", "PROPFIND",
                {"Authorization": f"Basic {auth}", "Depth": str(depth)})
    time.sleep(PAUSE)
    out = {}
    for resp in ET.fromstring(body).findall("d:response", DAV):
        href = urllib.parse.unquote(resp.find("d:href", DAV).text)
        prop = resp.find(".//d:prop", DAV)
        size = prop.find("d:getcontentlength", DAV)
        used = prop.find("d:quota-used-bytes", DAV)
        etag = prop.find("d:getetag", DAV)
        modified = prop.find("d:getlastmodified", DAV)
        out[href.removeprefix("/public.php/webdav/")] = {
            "size": int((size if size is not None else used).text),
            "etag": etag.text.strip('"') if etag is not None else None,
            "last_modified": dt.datetime.strptime(modified.text, "%a, %d %b %Y %H:%M:%S GMT")
            .strftime("%Y-%m-%dT%H:%M:%SZ"),
            "folder": size is None,
        }
    return out


def producer_signal() -> dict:
    """The cheap change signal: the share root's ETag and byte count (one request)."""
    root = propfind("", 0)[""]
    return {"etag": root["etag"], "bytes": root["size"]}


def producer_listing() -> dict:
    root = propfind("", 1)
    cogs = propfind("3deg_cogs/", 1)
    files = {k: v for k, v in root.items() if not v["folder"]}
    tiles = {k.removeprefix("3deg_cogs/"): v for k, v in cogs.items()
             if k.endswith(".tif")}
    return {"signal": {"etag": root[""]["etag"], "bytes": root[""]["size"]},
            "files": files, "tiles": tiles}


def s3_client():
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=COPY_ENDPOINT, region_name="us-east-1",
                        config=Config(signature_version=UNSIGNED,
                                      retries={"max_attempts": 8, "mode": "standard"}))


def copy_listing() -> dict[str, dict]:
    client = s3_client()
    out = {}
    for layer in LAYERS:
        pages = client.get_paginator("list_objects_v2").paginate(
            Bucket=COPY_BUCKET, Prefix=f"{COPY_PREFIX}/{layer}/tiles/")
        for page in pages:
            for obj in page.get("Contents", []):
                out[obj["Key"]] = {
                    "size": obj["Size"], "etag": obj["ETag"].strip('"'),
                    "last_modified": obj["LastModified"].astimezone(dt.timezone.utc)
                    .strftime("%Y-%m-%dT%H:%M:%SZ")}
    return out


def listing_digest(listing: dict[str, dict]) -> str:
    text = "\n".join(f"{k}\t{v['size']}\t{v['etag']}" for k, v in sorted(listing.items()))
    return hashlib.sha256(text.encode()).hexdigest()


def copy_manifest() -> dict[str, str]:
    """{copy key: sha256} from the copy's manifest TSVs (path, bytes, sha256, source, time)."""
    client = s3_client()
    keys = [o["Key"] for page in client.get_paginator("list_objects_v2").paginate(
        Bucket=COPY_BUCKET, Prefix=COPY_MANIFEST_PREFIX) for o in page.get("Contents", [])
        if o["Key"].endswith(".tsv")]
    out: dict[str, str] = {}
    for key in sorted(keys):
        text = http(f"{COPY_HTTPS}/{key}").decode()
        for line in text.splitlines():
            cols = line.split("\t")
            if len(cols) < 3 or cols[0] == "path":
                continue
            path, _size, sha = cols[:3]
            if path in out and out[path] != sha:
                raise SystemExit(f"the copy's manifest gives two sha256 values for {path}")
            out[path] = sha
    return out


PRODUCER_DOCS = ("README.txt", "LICENSE.txt")


def producer_docs() -> dict[str, str]:
    """sha256 of the producer's README.txt and LICENSE.txt, which the catalog
    republishes from tools/producer/. Stops when the share's copy differs,
    so an edited licence or citation is reviewed rather than replaced by the
    old text."""
    auth = b64encode(f"{SHARE_TOKEN}:".encode()).decode()
    out, changed = {}, []
    for name in PRODUCER_DOCS:
        body = http(f"{WEBDAV}/{name}", headers={"Authorization": f"Basic {auth}"})
        time.sleep(PAUSE)
        out[name] = hashlib.sha256(body).hexdigest()
        local = PRODUCER_DIR / name
        if not local.exists() or hashlib.sha256(local.read_bytes()).hexdigest() != out[name]:
            changed.append(name)
    if changed:
        raise SystemExit(f"the producer's {', '.join(changed)} differ from tools/producer/: "
                         "read the new text, update tools/producer/ and the docs that quote it, "
                         "then rerun")
    return out


def build_state() -> dict:
    producer = producer_listing()
    docs = producer_docs()
    copy = copy_listing()
    manifest = copy_manifest()
    problems: list[str] = []
    tiles: dict[str, dict] = {}
    for name, meta in sorted(producer["tiles"].items()):
        m = TILE_RE.match(name)
        if not m:
            problems.append(f"the share holds a tile file with an unknown name: {name}")
            continue
        tile, layer = m.group("tile"), "sd" if m.group("sd") else "height"
        key = copy_key(tile, layer)
        obj = copy.get(key)
        if obj is None:
            problems.append(f"{name}: not in the copy")
            continue
        if obj["size"] != meta["size"]:
            problems.append(f"{name}: {meta['size']} bytes on the share, {obj['size']} in the copy")
            continue
        sha = manifest.get(key)
        if not sha:
            problems.append(f"{name}: the copy's manifest has no sha256")
            continue
        entry = {"key": key, "size": obj["size"], "etag": obj["etag"],
                 "last_modified": obj["last_modified"], "sha256": sha,
                 "producer_modified": meta["last_modified"]}
        if "-" not in obj["etag"]:
            entry["md5"] = obj["etag"]
        tiles.setdefault(tile, {})[layer] = entry
    extra = set(copy) - {t[layer]["key"] for t in tiles.values() for layer in t}
    if extra:
        problems.append(f"the copy holds {len(extra)} tiles the share does not, "
                        f"e.g. {sorted(extra)[:3]}")
    for layer in LAYERS:
        n = sum(1 for t in tiles.values() if layer in t)
        if n != TILE_COUNT:
            problems.append(f"{n} {layer} tiles, the producer's README lists {TILE_COUNT}")
    incomplete = [t for t, v in tiles.items() if set(v) != set(LAYERS)]
    if incomplete:
        problems.append(f"{len(incomplete)} tiles lack a layer, e.g. {incomplete[:3]}")
    if problems:
        raise SystemExit("the copy does not match the producer's release:\n  "
                         + "\n  ".join(problems[:20]))
    return {
        "synced": now(),
        "producer": {"signal": producer["signal"], "files": producer["files"],
                     "docs_sha256": docs},
        "copy": {"digest": listing_digest(copy), "objects": len(copy)},
        "tiles": tiles,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="report whether the share or the copy changed since the state")
    args = ap.parse_args()
    if args.check:
        state = read_json(STATE)
        signal = producer_signal()
        digest = listing_digest(copy_listing())
        changed = []
        if signal != state["producer"]["signal"]:
            changed.append(f"producer share {state['producer']['signal']} -> {signal}")
        if digest != state["copy"]["digest"]:
            changed.append("the copy's listing")
        print("changed: " + "; ".join(changed) if changed else "unchanged")
        return 0
    state = build_state()
    write_json(STATE, state)
    total = sum(e["size"] for t in state["tiles"].values() for e in t.values())
    print(f"{len(state['tiles'])} tiles, {total:,} bytes; state written to {STATE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
