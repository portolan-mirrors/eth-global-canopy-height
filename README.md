# ETH Global Canopy Height 2020 (Portolan catalog)

A [Portolan](https://www.portolan-sdi.org/) catalog of the
[ETH Global Canopy Height 2020](https://langnico.github.io/globalcanopyheight/)
map: canopy top height at 10 m for the land surface, with its predictive
standard deviation, by the EcoVision Lab at ETH Zurich
([Lang et al. 2023](https://doi.org/10.1038/s41559-023-02206-6); data
[10.3929/ethz-b-000609802](https://doi.org/10.3929/ethz-b-000609802), CC BY 4.0).

- Catalog: <https://data.source.coop/portolan-mirrors/eth-global-canopy-height/catalog.json>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/eth-global-canopy-height/catalog.json>
- Hosting: <https://source.coop/portolan-mirrors/eth-global-canopy-height>
- Tracking issue: [portolan-data#207](https://github.com/portolan-sdi/portolan-data/issues/207)

One collection, one item per 3 x 3 degree tile (2,651), each with a `height`
and an `sd` cloud-optimized GeoTIFF. The items link the Boettiger Lab's
byte-for-byte copy of the producer's files, which browsers can read; the
producer's own share sends no CORS headers. See [AGENTS.md](AGENTS.md) for
how the catalog is built and checked.

## How this mirror stays current

`.github/workflows/sync.yml` runs every Wednesday. It sends one WebDAV request
to the producer's share (its root ETag and byte count) and lists the copy (six
S3 list calls), and compares both with the published state,
`sync/state.json`. When nothing changed it stops. When either changed, it
relists both, stops with an issue if the copy no longer matches the share,
and otherwise rebuilds the overviews, the thumbnail and the tree, gates them,
publishes the catalog and then the state, and commits the tracked files the
rebuild rewrote. Every run, changed or not, ends with the documented SQL,
Python and bash recipes against the published catalog
(`tests/test_doc_queries.py`). It authenticates with the organization's OIDC
role; the repository holds no secret.

`.github/workflows/publish.yml` republishes the metadata on every push to
main, rebuilt from the published state.

Contact: nissim@radiant.earth.
