"""Keep the catalog current with the producer's share and the copy it links.

The producer's release is frozen (version 1, files dated 2022 to 2023), but
a new version or a replaced tile must still reach the catalog. Each run:

1. fetches the published state (sync/state.json), or uses the local one;
2. asks the share for its root ETag and byte count (one WebDAV request) and
   lists the copy (six S3 list calls), and compares them with the state;
3. stops there, writing and publishing nothing, when both are unchanged;
4. otherwise relists everything (tools/upstream.py, which stops when the copy
   does not match the share), rebuilds both overviews and the thumbnail, and
   regenerates the tree. Publishing is the workflow's next step.

    python tools/sync.py                 # check; rebuild only on a change
    python tools/sync.py --force         # rebuild even when nothing changed
    python tools/sync.py --check-only    # report, change nothing

Writes ``changed=true|false`` to $GITHUB_OUTPUT when that is set.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PUBLIC, ROOT, STATE, read_json, write_json  # noqa: E402
import upstream  # noqa: E402

SCRATCH = Path(os.environ.get("SYNC_SCRATCH", "/scratch/work/eth-global-canopy-height"))


def published_state() -> dict | None:
    try:
        return json.loads(urllib.request.urlopen(f"{PUBLIC}/sync/state.json", timeout=120).read())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def changes(state: dict) -> list[str]:
    out = []
    signal = upstream.producer_signal()
    if signal != state["producer"]["signal"]:
        out.append(f"the producer's share changed: {state['producer']['signal']} -> {signal}")
    digest = upstream.listing_digest(upstream.copy_listing())
    if digest != state["copy"]["digest"]:
        out.append("the copy's listing changed")
    return out


def run(*args: str) -> None:
    print("+ " + " ".join(args), flush=True)
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT)


def output(changed: bool) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as handle:
            handle.write(f"changed={'true' if changed else 'false'}\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--local", action="store_true",
                    help="compare with work/state/tiles.json, not the published state")
    args = ap.parse_args()
    state = read_json(STATE) if args.local else published_state()
    if state is None:
        print("no published state yet: a full build is due")
        found = ["no published state"]
    else:
        found = changes(state)
    for line in found:
        print(line)
    if not found and not args.force:
        print("unchanged: nothing to rebuild")
        output(False)
        return 0
    if args.check_only:
        output(bool(found))
        return 0
    previous = state or {}
    run("tools/upstream.py")
    # Keep the sample check from the last build: it is a record of what was
    # verified, and verify_sample.py reruns only by hand.
    if previous.get("verify"):
        fresh = read_json(STATE)
        fresh["verify"] = previous["verify"]
        write_json(STATE, fresh)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    run("tools/make_overview.py", "grid", "--scratch", str(SCRATCH))
    run("tools/make_overview.py", "render", "--scratch", str(SCRATCH),
        "--out", "catalog/canopy-height-2020")
    run("tools/make_thumbnail.py")
    run("tools/build_catalog.py")
    output(True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
