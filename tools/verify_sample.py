"""Check a random sample of the copy's tiles against the producer's share.

Each sampled tile is streamed once from the producer's libdrive share (one
request at a time) and once from the copy, hashed in memory, and compared
with the sha256 in the state (the copy's manifest). Nothing is written to
disk except the report, which also goes into the state (``verify``). The share is a university file server, so the run
is serial and slow on purpose.

    python tools/verify_sample.py --n 20 --seed 207 --out work/state/verify.json
"""
from __future__ import annotations

import argparse
import hashlib
import random
import sys
import time
import urllib.request
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import COPY_HTTPS, SHARE_TOKEN, STATE, WEBDAV, file_name, read_json, write_json  # noqa: E402
from upstream import UA, now  # noqa: E402


def stream_sha256(url: str, headers: dict | None = None) -> tuple[str, int, float]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    digest, n, t = hashlib.sha256(), 0, time.time()
    with urllib.request.urlopen(req, timeout=600) as resp:
        for chunk in iter(lambda: resp.read(1 << 20), b""):
            digest.update(chunk)
            n += len(chunk)
    return digest.hexdigest(), n, time.time() - t


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=207)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    state = read_json(STATE)
    pairs = sorted((t, layer) for t, v in state["tiles"].items() for layer in v)
    sample = random.Random(args.seed).sample(pairs, args.n)
    auth = {"Authorization": "Basic " + b64encode(f"{SHARE_TOKEN}:".encode()).decode()}
    results = []
    for tile, layer in sample:
        entry = state["tiles"][tile][layer]
        name = file_name(tile, layer)
        prod, n1, s1 = stream_sha256(f"{WEBDAV}/3deg_cogs/{name}", auth)
        time.sleep(2)
        copy, n2, s2 = stream_sha256(f"{COPY_HTTPS}/{entry['key']}")
        ok = prod == copy == entry["sha256"] and n1 == n2 == entry["size"]
        results.append({"tile": tile, "layer": layer, "size": entry["size"], "ok": ok,
                        "producer_sha256": prod, "copy_sha256": copy,
                        "manifest_sha256": entry["sha256"],
                        "producer_seconds": round(s1, 1), "copy_seconds": round(s2, 1)})
        print(f"{name}: {'OK' if ok else 'MISMATCH'} {entry['size']:,} B "
              f"(share {s1:.0f} s, copy {s2:.0f} s)", flush=True)
    report = {"checked": now(), "seed": args.seed, "results": results}
    write_json(args.out, report)
    # The catalog's provenance text cites the check, so it lives in the state.
    state = read_json(STATE)
    state["verify"] = report
    write_json(STATE, state)
    bad = [r for r in results if not r["ok"]]
    print(f"{len(results) - len(bad)}/{len(results)} identical")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
