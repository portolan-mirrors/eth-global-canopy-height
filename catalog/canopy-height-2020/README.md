# Global canopy height 2020, 10 m (ETH, Lang et al. 2023)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/eth-global-canopy-height/canopy-height-2020/collection.json) · [Source repository](https://github.com/portolan-mirrors/eth-global-canopy-height) · [Report a problem](https://github.com/portolan-mirrors/eth-global-canopy-height/issues) · [Hosting repository](https://source.coop/portolan-mirrors/eth-global-canopy-height)

Canopy top height for 2020 at 10 m, from the EcoVision Lab at ETH Zurich ([Lang et al. 2023](https://doi.org/10.1038/s41559-023-02206-6)). A deep learning model trained on GEDI lidar heights estimates height and its predictive standard deviation from Sentinel-2 images. One item per 3 x 3 degree tile (2,651), each with a `height` and an `sd` COG, the producer's files linked byte for byte from a copy that browsers can read. `items.parquet` indexes every tile, and three overview COGs (about 306 m) draw the height, the standard deviation and the relative uncertainty of the whole map.

## What the map shows

The map gives the height of the vegetation's top for every 10 m of land in 2020, with its own uncertainty. The paper's authors used it to find that "only 5% of the global landmass is covered by trees taller than 30 m", and that "only 34% of these tall canopies are located within protected areas". Their examples of what it shows range "from harvesting patterns from forestry in Washington state, United States (A), through gallery forests along permanent rivers and ground water in the forest–savannah of northern Cameroon (B), to dense tropical broadleaf forest in Borneo, Malaysia (C)". The thumbnail frames the first of these, western Washington: the patchwork of forestry plots west of the Cascades beside the tall forest of the Olympic Peninsula.

## Quickstart

Find the tile under a point in the index, then read the height there with range requests (the COG header and one block, not the whole tile). 255 is no data. The [agent guide](AGENTS.md) has the columns, the quirks and more recipes.

```python
import duckdb, numpy as np, rasterio
lon, lat = 11.6, -0.2  # central Gabon
[(href,)] = duckdb.sql(f"""
    SELECT assets.height.href
    FROM read_parquet('https://data.source.coop/portolan-mirrors/eth-global-canopy-height/canopy-height-2020/items.parquet')
    WHERE bbox.xmin <= {lon} AND bbox.xmax > {lon} AND bbox.ymin <= {lat} AND bbox.ymax > {lat}
""").fetchall()
with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'), rasterio.open(href) as src:
    value = next(src.sample([(lon, lat)], masked=True))[0]
    print(href.rsplit('/', 1)[1], 'no data' if value is np.ma.masked else f'{value} m')
```

## What the layers mean

Quoted from [Lang et al. (2023)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10627820/):

- Height: "The canopy-top height is defined as RH98, the relative height at which 98% of the energy has been returned, and was derived from GEDI L1B version 1 waveforms collected between April and August in the years 2019 and 2020."
- Images: "For every tile and relevant orbit, the ten images with least cloud cover between May and September 2020 are selected for processing."
- Standard deviation: Fig. 2b of the paper is the "Predictive standard deviation of canopy-top height estimates". Each network "outputs not only a point estimate per pixel but also an associated variance", and an ensemble of five networks adds the model uncertainty.
- Masking: "We apply only minimal post-processing and mask out built-up areas, snow, ice and permanent water bodies according to the ESA WorldCover classification, setting their canopy height to 'no data' (value: 255)."

## Accuracy and limits

Quoted from the paper:

- "The root mean square error (RMSE) over all validation samples (without height balancing) is 6.0 m, with a bias of 1.3 m", against held-out GEDI footprints.
- "we observe a deterioration of the uncertainty calibration for low values (<4 m standard deviation". "it may be advisable to re-calibrate in post-processing depending on the intended application and region of interest."
- "by filtering out the 20% most uncertain canopy height estimates, overall RMSE is reduced by 13% (from 6.0 m to 5.2 m)".
- "some regions such as Alaska, Yukon (northwestern Canada) and Tibet exhibit high predictive uncertainty".
- "misalignments caused by the geolocation uncertainty (15-20 m) of the GEDI version 1 data" limit the effective resolution below the 10 m pixel size.

## Legend

Canopy top height (`height`, the default style):

| Value (m) | Colour | Label |
|---|---|---|
| 0 | `#f3efdc` | 0 m (no canopy) |
| 1 to 4 | `#dfe6a8` | 1 to 4 m |
| 5 to 9 | `#b5d47e` | 5 to 9 m |
| 10 to 14 | `#80bc63` | 10 to 14 m |
| 15 to 19 | `#4ea24f` | 15 to 19 m |
| 20 to 24 | `#2a8641` | 20 to 24 m |
| 25 to 29 | `#146a36` | 25 to 29 m |
| 30 to 39 | `#08502b` | 30 to 39 m |
| 40 to 254 | `#03301b` | 40 m and more |
| 255 | transparent | no data (masked or not mapped) |

Predictive standard deviation (`sd`):

| Value (m) | Colour | Label |
|---|---|---|
| 0 to 1 | `#fcf6bf` | 0 to 1 m |
| 2 to 3 | `#fdd18d` | 2 to 3 m |
| 4 to 5 | `#fba16a` | 4 to 5 m |
| 6 to 7 | `#ef6a5c` | 6 to 7 m |
| 8 to 9 | `#cf4370` | 8 to 9 m |
| 10 to 14 | `#9b2f80` | 10 to 14 m |
| 15 to 254 | `#5a167c` | 15 m and more |
| 255 | transparent | no data (masked or not mapped) |

Relative uncertainty (`relsd`, a style of this catalog): the standard deviation as a percentage of the height, from the two overviews. The paper filters estimates by this ratio ("the 20% of estimates with the highest relative standard deviation are removed"). There is no 10 m tile of it; compute it from the two assets, as in the [agent guide](AGENTS.md).

| Value (%) | Colour | Label |
|---|---|---|
| 0 to 9 | `#2c7bb6` | under 10% |
| 10 to 19 | `#abd9e9` | 10 to 19% |
| 20 to 39 | `#ffffbf` | 20 to 39% |
| 40 to 69 | `#fdae61` | 40 to 69% |
| 70 to 99 | `#f46d43` | 70 to 99% |
| 100 to 254 | `#a50026` | 100% and more |
| none | transparent | height under 1 m, or no data |

The item pages draw the 10 m tiles with the first two tables' bins (the `renders` of each item). The collection styles draw the overviews.

## Uses, biases and uses to avoid

Uses the paper names:

- Carbon: "Canopy-top height is an important indicator of biomass and the associated, global aboveground carbon stock".
- Biodiversity: canopy height models "directly characterize habitat heterogeneity", and "canopy height has been ranked as a high-priority biodiversity variable to be observed from space".
- Conservation: "canopy height and its spatial homogeneity can serve as an ecological indicator to identify forest areas with high integrity and conservation value".

Biases the paper names:

- Low vegetation reads high: "a slight overestimation of low canopy heights" is "the price we pay for improving the performance on tall canopies". The paper's mitigation: "the tendency to overestimate some of the low vegetation <5 m can also be removed by using our estimated uncertainty to filter out, for example, the 20% of validation points with the highest relative standard deviation".
- Built-up areas, snow, ice and permanent water are masked (nodata), so a sum over a region leaves them out.

Uses to avoid, and why:

- Change between years. The map is one year (2020). The paper's own multi-year test says "the sensitivity of detectable changes such as annual growth might be limited by the model accuracy and remains to be evaluated".
- Single trees or gaps smaller than a few pixels. The model was trained on sparse GEDI footprints, so it "never explicitly sees high-frequency variations of the canopy height between adjacent pixels".
- Areas in square metres straight from the tiles. The pixels are 1/12000 degree, not 10 m squares; reproject first.

## Measured from the overview grid

`tools/make_overview.py grid` reads every tile at 1125 x 1125 pixels (the tiles' fifth internal overview, about 296 m). These are shares of pixels, not of area: a pixel of a degree grid (or of Web Mercator, for the relative uncertainty) covers less ground toward the poles, so boreal and tundra land weighs more here than on the ground. The paper's 5% of the landmass is an area share. Over the pixels with a value in that grid:

- 29.2% have a height of 0 m, and 4.8% have 30 m or more.
- 45.2% have a standard deviation under 4 m, the range where the paper reports weaker calibration.
- In the zoom-9 relative uncertainty overview, 38.2% of the pixels with a height of 1 m or more have a standard deviation as large as the height or larger.

The internal overviews are the producer's, and the producer does not state how they were resampled. Use the 10 m tiles for analysis.

## Files

| Asset | Where | Size |
|---|---|---:|
| `height`, one per item | Boettiger Lab copy, `https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020/height/tiles/` | 375.7 GB in 2,651 files |
| `sd`, one per item | Boettiger Lab copy, `https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020/sd/tiles/` | 317.2 GB in 2,651 files |
| `overview-height` | this catalog, `overview-height.tif` | 896 MB |
| `overview-sd` | this catalog, `overview-sd.tif` | 944 MB |
| `overview-relsd` | this catalog, `overview-relsd.tif` | 822 MB |
| `items` | this catalog, `items.parquet` (one row per item) | 682 kB |

## Provenance

- Producer: EcoVision Lab, ETH Zurich. Dataset record: [10.3929/ethz-b-000609802](https://doi.org/10.3929/ethz-b-000609802), published 2022-05-04. Files: the [libdrive share](https://libdrive.ethz.ch/index.php/s/cO8or7iOe5dT2Rt), folder `3deg_cogs/`, which sends no CORS headers.
- Copy that the items link: the [Boettiger Lab](https://github.com/boettiger-lab/data-workflows) downloaded the share on 2026-10-29 and published the files unchanged ([ingest record](https://github.com/boettiger-lab/data-workflows/issues/440)). Its manifest gives the sha256 of every file, which the items carry as `file:checksum`.
- Checks by this catalog: `tools/upstream.py` lists the share (WebDAV) and the copy (S3) and stops the build unless every file is in both at the same size. `tools/verify_sample.py` streamed 20 randomly chosen tiles from both hosts on 2026-12-25: 20 of them had the same sha256 on the share, in the copy and in the manifest.
- Built by this catalog: the items, `items.parquet`, the three overviews, the styles and the thumbnail. The producer's README.txt and LICENSE.txt are copied unchanged under `producer/`.

## License and citation

CC BY 4.0. The producer's LICENSE.txt: "Publications, models and data products that make use of these datasets must include proper acknowledgement, including citing the datasets and the journal article".

- Lang, N., Jetz, W., Schindler, K., & Wegner, J. D. (2023). A high-resolution canopy height model of the Earth. Nature Ecology & Evolution, 7(11), 1778-1789. [10.1038/s41559-023-02206-6](https://doi.org/10.1038/s41559-023-02206-6)
- Lang, N., Schindler, K., & Wegner, J. D. (2022). ETH_GlobalCanopyHeight_10m_2020_version1. ETH Zurich. [10.3929/ethz-b-000609802](https://doi.org/10.3929/ethz-b-000609802)
