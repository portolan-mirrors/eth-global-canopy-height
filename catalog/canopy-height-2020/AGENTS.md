# Agent guide: canopy-height-2020

Every claim here is quoted from the producer or the paper, or measured. Every recipe runs in this catalog's tests.

## The data

- Two layers per tile: `height` (canopy top height, GEDI RH98, m) and `sd` (predictive standard deviation of that height, m). Both are uint8, whole metres. 255 is nodata in both (producer README.txt: "Nodata Value: 255").
- CRS: EPSG:4326 (README.txt: "CRS: EPSG:4326 (geographic latitude/longitude)"). A pixel is 1/12000 degree, so it is 9.3 m wide at the equator and narrower toward the poles. Reproject before you measure areas.
- Tiles: 3 x 3 degrees, 36000 x 36000 pixels, named by the south-west corner (`S03E009` covers longitude 9 to 12, latitude -3 to 0).
- The tiles cover land only; the sea has no tile. `collection.json` has the extent, and `SELECT count(*)` on the index the number of tiles.
- The producer masked "built-up areas, snow, ice and permanent water bodies" with ESA WorldCover (paper, Methods). 0 m is a real value (no canopy), not nodata.
- The paper reports weaker uncertainty calibration below 4 m standard deviation, and suggests filtering the most uncertain estimates. See the README.

## Index columns (`items.parquet`)

| Column | Meaning |
|---|---|
| `id` | Tile name, the south-west corner, such as `N00E009` |
| `bbox` | Struct `xmin, ymin, xmax, ymax` in degrees |
| `geometry` | Tile footprint polygon |
| `assets.height.href`, `assets.sd.href` | HTTPS URLs of the two COGs |
| `assets.*.file:size`, `assets.*.file:checksum` | Bytes, and sha256 as a multihash (`1220` + hex) |
| `eth_gch:macrotile`, `eth_gch:block` | The subcatalogs the item sits in |
| `eth_gch:copy_md5` | MD5 of each file in the copy, where the copy's ETag is one |

## Recipes

Tiles in a bounding box (here, Gabon):

```sql
SELECT id, assets.height.href AS height
FROM read_parquet('https://data.source.coop/portolan-mirrors/eth-global-canopy-height/canopy-height-2020/items.parquet')
WHERE bbox.xmax > 8.7 AND bbox.xmin < 14.5 AND bbox.ymax > -3.9 AND bbox.ymin < 2.3
ORDER BY id;
```

Bytes per layer, from the index:

```sql
SELECT count(*) AS tiles,
       round(sum(assets.height."file:size") / 1e9, 1) AS height_gb,
       round(sum(assets.sd."file:size") / 1e9, 1) AS sd_gb
FROM read_parquet('https://data.source.coop/portolan-mirrors/eth-global-canopy-height/canopy-height-2020/items.parquet');
```

Height and its uncertainty at one point, and the height without the pixels whose relative uncertainty (sd / height, the ratio of the `relsd` style) is 50% or more, with range reads of a small window. The 50% cut is this example's choice, not the producer's:

```python
import numpy as np, rasterio
from rasterio.windows import from_bounds
base = 'https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020'
lon, lat, tile = 11.6, -0.2, 'S03E009'
out = {}
with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
    for layer, suffix in (('height', ''), ('sd', '_SD')):
        url = f'{base}/{layer}/tiles/ETH_GlobalCanopyHeight_10m_2020_{tile}_Map{suffix}.tif'
        with rasterio.open(url) as src:
            w = from_bounds(lon - 0.02, lat - 0.02, lon + 0.02, lat + 0.02, src.transform)
            out[layer] = src.read(1, window=w, masked=True).astype('float32')
h, sd = out['height'], out['sd']
keep = ~h.mask & (sd < 0.5 * np.maximum(h, 1))
print('mean height', round(float(h.mean()), 1), 'm; mean sd', round(float(sd.mean()), 1),
      'm; kept', int(keep.sum()), 'of', int((~h.mask).sum()), 'pixels;',
      'mean kept height', round(float(h[keep].mean()), 1), 'm')
```

With the GDAL command line, one value:

```bash
gdallocationinfo -valonly -wgs84 \
  /vsicurl/https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020/height/tiles/ETH_GlobalCanopyHeight_10m_2020_S03E009_Map.tif \
  11.6 -0.2
```

## Other forms of the same data

- The Boettiger Lab also publishes one VRT per layer over the copy (`https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020/height.vrt`, `sd.vrt`) and H3 resolution 9 cell means; see their [STAC collection](https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020/stac-collection.json). This catalog does not check those derived files.
- The producer's project page lists Google Earth Engine assets `users/nlang/ETH_GlobalCanopyHeight_2020_10m_v1` and `users/nlang/ETH_GlobalCanopyHeightSD_2020_10m_v1` ([project page](https://langnico.github.io/globalcanopyheight/)).
