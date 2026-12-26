#!/usr/bin/env python3
"""Run every SQL, Python and bash fence in the published docs; fail on an
error or an empty result.

The docs under catalog/ are the only copy of the queries: this reads them
from the Markdown. SQL runs in DuckDB (httpfs, spatial), Python in a
subprocess with this interpreter. A fence preceded by ``<!-- no-rows -->``
may return no rows. Every macrotile and block guide shares one query shape,
so the first of each runs, and its query must return exactly its folder's
tiles.

    python tests/test_doc_queries.py                     # published URLs
    DOCS_BASE=catalog python tests/test_doc_queries.py   # before publishing
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
PUBLIC = "https://data.source.coop/portolan-mirrors/eth-global-canopy-height"
LOCAL = os.environ.get("DOCS_BASE")
FENCE = re.compile(r"(<!-- no-rows -->\s*)?```(sql|python|bash)\n(.*?)```", re.S)


def docs() -> list[Path]:
    out = [CATALOG / "README.md", CATALOG / "AGENTS.md"]
    for coll in sorted(CATALOG.glob("*/collection.json")):
        cdir = coll.parent
        out += [cdir / "README.md", cdir / "AGENTS.md"]
        out += sorted(cdir.glob("*/AGENTS.md"))[:1]
        out += sorted(cdir.glob("*/*/AGENTS.md"))[:1]
    return [p for p in out if p.exists()]


def folder_tiles(guide: Path) -> set[str] | None:
    if guide.parent == CATALOG or (guide.parent / "collection.json").exists():
        return None
    return {p.stem for p in guide.parent.rglob("*.json") if p.stem == p.parent.name}


def localize(code: str, lang: str) -> str:
    if not LOCAL:
        return code
    local = str((ROOT / LOCAL).resolve())
    return code.replace(PUBLIC, local if lang == "sql" else f"file://{local}")


def run_sql(code: str) -> list:
    con = duckdb.connect()
    con.sql("INSTALL httpfs; LOAD httpfs;")
    result = []
    for stmt in [s.strip() for s in code.split(";") if s.strip()]:
        rel = con.sql(stmt)
        if rel is not None:
            result = rel.fetchall()
            print("    " + repr(result[:3])[:300])
    return result


def run_python(code: str, lang: str = "python") -> int:
    """Run a Python or bash fence without credentials; the number of lines it
    printed."""
    # As a reader runs them: no AWS variable at all. The publish job's OIDC
    # credentials would otherwise make rasterio build a boto3 session.
    env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
    env.update(AWS_CONFIG_FILE=os.devnull, AWS_SHARED_CREDENTIALS_FILE=os.devnull)
    cmd = [sys.executable, "-c", code] if lang == "python" else \
        ["bash", "-euo", "pipefail", "-c", code]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip().splitlines()[-1] if proc.stderr else "failed")
    print("    " + proc.stdout.strip()[:300])
    return len(proc.stdout.strip().splitlines())


failures, ran = [], 0
for path in docs():
    body = path.read_text()
    for m in FENCE.finditer(body):
        allow_empty, lang, code = bool(m.group(1)), m.group(2), localize(m.group(3), m.group(2))
        where = f"{path.relative_to(ROOT)} ({lang}, line {body[:m.start()].count(chr(10)) + 1})"
        print(f"run {where}")
        ran += 1
        try:
            result = run_sql(code) if lang == "sql" else None
            rows = len(result) if lang == "sql" else run_python(code, lang)
        except Exception as exc:  # noqa: BLE001 - report every failing fence
            failures.append(f"{where}: {exc}")
            continue
        if rows == 0 and not allow_empty:
            failures.append(f"{where}: returned no rows")
        expected = folder_tiles(path) if lang == "sql" else None
        if expected is not None and {r[0] for r in result} != expected:
            failures.append(f"{where}: returned {len(result)} tiles, the folder holds "
                            f"{len(expected)}")

print(f"\n{ran} fence(s) run")
if ran == 0:
    failures.append("no SQL, Python or bash fence found under catalog/")
if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("every documented query ran")
