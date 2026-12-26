# ETH Global Canopy Height 2020

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/eth-global-canopy-height/catalog.json) · [Source repository](https://github.com/portolan-mirrors/eth-global-canopy-height) · [Report a problem](https://github.com/portolan-mirrors/eth-global-canopy-height/issues) · [Hosting repository](https://source.coop/portolan-mirrors/eth-global-canopy-height)

A Portolan catalog of the [ETH Global Canopy Height 2020](https://langnico.github.io/globalcanopyheight/) map: canopy top height at 10 m for the land surface, made by the EcoVision Lab at ETH Zurich from Sentinel-2 images and GEDI lidar, with a per-pixel predictive standard deviation. One collection of 2,651 items, one per 3 x 3 degree tile, each with a height and a standard deviation cloud-optimized GeoTIFF that browsers can read. 

| Collection | Items | Height tiles | Standard deviation tiles |
|---|---:|---:|---:|
| [canopy-height-2020](canopy-height-2020/README.md) | 2,651 | 375.7 GB | 317.2 GB |

## Where the bytes are

The producer publishes the tiles on an ETH Zurich [libdrive share](https://libdrive.ethz.ch/index.php/s/cO8or7iOe5dT2Rt), linked from the dataset record [10.3929/ethz-b-000609802](https://doi.org/10.3929/ethz-b-000609802). That share answers range requests but sends no CORS headers, so a browser cannot read it. The items link instead the [Boettiger Lab](https://github.com/boettiger-lab/data-workflows)'s copy of the same files on the National Research Platform's S3 endpoint (`https://s3-west.nrp-nautilus.io/public-land-cover/`), which sends CORS headers and answers range requests. This catalog does not copy the tiles again. On every sync, `tools/upstream.py` checks that the copy holds every file of the share at the same size, and `tools/verify_sample.py` hashed a sample of tiles from both hosts (see the [collection README](canopy-height-2020/README.md)).

This catalog hosts the metadata, the item index, three overview COGs, the styles and the thumbnail on Source Cooperative.

## License and citation

The producer's LICENSE.txt: "The ETH Global Canopy Height 2020 product is provided free of charge, without restriction of use. For the full license information see the Creative Commons Attribution 4.0 International License". It asks that "Publications, models and data products that make use of these datasets must include proper acknowledgement, including citing the datasets and the journal article".

- Article: Lang, N., Jetz, W., Schindler, K., & Wegner, J. D. (2023). A high-resolution canopy height model of the Earth. Nature Ecology & Evolution, 7(11), 1778-1789. [10.1038/s41559-023-02206-6](https://doi.org/10.1038/s41559-023-02206-6)
- Data: Lang, N., Schindler, K., & Wegner, J. D. (2022). ETH_GlobalCanopyHeight_10m_2020_version1. ETH Zurich. [10.3929/ethz-b-000609802](https://doi.org/10.3929/ethz-b-000609802)

## Maintainer

Portolan Mirrors, nissim@radiant.earth. The tools that build this catalog are in [portolan-mirrors/eth-global-canopy-height](https://github.com/portolan-mirrors/eth-global-canopy-height).
