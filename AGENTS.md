<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Before you start work, read [norms/repos.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md). Also read each norm the task touches: [norms/ci.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/ci.md) for a workflow or CI change, [norms/prose.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/prose.md) for prose you publish, and [norms/docs.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/docs.md) for docs. The [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) cover contribution, conduct, AI use, and security. Read the policy a task touches. Report a vulnerability as [SECURITY.md](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/SECURITY.md) says.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include each field the selected form requires. When the form has a Priority field, give one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

# ETH Global Canopy Height 2020: git-backed Portolan catalog

The tools and the tracked metadata of a Portolan catalog of the ETH Global
Canopy Height 2020 map at 10 m (Lang et al. 2023), published to Source
Cooperative at `s3://portolan-mirrors/eth-global-canopy-height` and served at
<https://data.source.coop/portolan-mirrors/eth-global-canopy-height/catalog.json>.
Tracking issue: [portolan-data#207](https://github.com/portolan-sdi/portolan-data/issues/207).
Contact: nissim@radiant.earth.

### Where the bytes are

The producer's tiles (2,651 height and 2,651 standard deviation COGs, 692.9 GB)
are on ETH Zurich's libdrive share, which sends no CORS headers. The items link
the Boettiger Lab's byte-for-byte copy on the NRP S3 endpoint
(`https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020/`),
which sends CORS headers and answers range requests. This catalog uploads no
tile. It hosts the metadata, `items.parquet`, the three overview COGs (built
here), the styles, the thumbnail, and copies of the producer's README.txt and
LICENSE.txt.

`tools/upstream.py` lists the share (WebDAV) and the copy (S3), and reads the
copy's sha256 manifest. It stops unless every share file is in the copy at the
same size, with a sha256. `tools/verify_sample.py` streams a random sample from
both hosts and compares hashes; it runs by hand (it is slow on purpose, the
share is a university file server: one request at a time).

### When the copy lags

If the producer publishes a new version, the copy may not have it yet, and
`tools/upstream.py` fails with the list of tiles that differ. The sync then
opens a "Scheduled sync failed" issue and publishes nothing. Ask the Boettiger
Lab ([data-workflows](https://github.com/boettiger-lab/data-workflows)) to
refresh the copy. Do not copy the tiles to Source Cooperative without an
approval: the release is 693 GB.

### Edit the generator, not its output

`tools/build_catalog.py` writes every STAC object, README.md and AGENTS.md
under `catalog/`, from `work/state/tiles.json` and the prose in
`tools/catalog_text.py`. The colour bins are in `tools/palette.py` (one table
for the overviews, the item renders and the legends). `tools/make_overview.py`
builds the overviews and `tools/make_thumbnail.py` the thumbnail. Item JSON,
the subcatalogs, `items.parquet` and the overviews are git-ignored.

### State

`work/state/tiles.json` holds both listings, the sha256 of every tile, the
overviews' digests and histograms, and the sample check. It is published at
`sync/state.json`. `tools/build_catalog.py --from-published` rebuilds the tree
from it. Never hand-edit it.

### Rebuild from scratch (about 15 minutes, 40 GB of memory)

```bash
.venv/bin/python tools/upstream.py
.venv/bin/python tools/verify_sample.py --n 20 --seed 207 --out work/state/verify.json
systemd-run --user --scope -p MemoryMax=40G .venv/bin/python tools/make_overview.py grid \
  --scratch /scratch/work/eth-global-canopy-height
systemd-run --user --scope -p MemoryMax=40G .venv/bin/python tools/make_overview.py render \
  --scratch /scratch/work/eth-global-canopy-height --out catalog/canopy-height-2020
.venv/bin/python tools/make_thumbnail.py
.venv/bin/python tools/build_catalog.py
.venv/bin/python tests/run_all.py
```

### Publishing

CI publishes: `.github/workflows/publish.yml` on every push to main (while that
commit is the tip), and `.github/workflows/sync.yml` weekly after a change
upstream, both with the org's OIDC role. To publish by hand from the VM:

```bash
env -u AWS_PROFILE .venv/bin/python tools/publish.py --via-proxy --confirm \
  && env -u AWS_PROFILE .venv/bin/python tools/publish_state.py --via-proxy --confirm
```

`tools/publish.py` runs `tools/preflight.py` first, uploads only changed files
and never deletes. This repository does not use `portolan push`.

### Validation

`python3 tests/run_all.py` after a build. `tests/test_doc_queries.py` runs the
documented SQL, Python and bash recipes (published URLs, or `DOCS_BASE=catalog`
before a publish; bash needs the GDAL command-line tools). The sync runs it
weekly, and the publish workflow after each publish.
Do not run `portolan check` with the data scope: it would read every tile.
