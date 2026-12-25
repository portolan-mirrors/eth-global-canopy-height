#!/usr/bin/env python3
"""Upload the state the published catalog was built from, to <prefix>/sync/.

work/state/tiles.json holds the listing of the producer's share and of the
copy, the sha256 of every tile, the overviews' digests and the sample check.
tools/sync.py compares the next listings with it, and
tools/build_catalog.py --from-published rebuilds the tree from it. Run it
only after tools/publish.py --confirm succeeded: the state must never get
ahead of the published catalog, or the next sync would see no change.

    .venv/bin/python tools/publish_state.py [--via-proxy] --confirm
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish  # noqa: E402
from common import STATE  # noqa: E402


def check(path: Path = STATE) -> None:
    if not path.exists():
        sys.exit(f"missing {path}; run tools/upstream.py first")
    state = json.loads(path.read_text())
    if not state.get("tiles") or not state.get("synced"):
        sys.exit(f"{path} lists no tiles")
    if not state.get("overviews"):
        sys.exit(f"{path} has no overview record; run tools/make_overview.py render")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--confirm", action="store_true", help="actually upload")
    parser.add_argument("--via-proxy", action="store_true",
                        help="write through data.source.coop (see publish.py)")
    args = parser.parse_args()
    check()
    config = publish.load_config()
    if args.via_proxy:
        config = publish.via_proxy(config)
    bucket, prefix = publish.split_s3_uri(config["write_prefix"])
    key = f"{prefix}/sync/state.json"
    print(f"  {'upload' if args.confirm else 'would upload'}  s3://{bucket}/{key}")
    if not args.confirm:
        print("dry run. re-run with --confirm to upload.")
        return 0
    client = publish.s3_client(publish.aws_session(config), config)
    client.upload_file(str(STATE), bucket, key, ExtraArgs={"ContentType": "application/json"})
    print("uploaded the state")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
