# Agent guide: ETH Global Canopy Height 2020

Every claim here is quoted from a named source or measured from the data. The recipes run in this catalog's tests. The collection guide, [canopy-height-2020/AGENTS.md](canopy-height-2020/AGENTS.md), has the columns, the quirks and more recipes.

## Layout

- One collection, `canopy-height-2020`. Its items are the producer's 3 x 3 degree tiles, 2,651 of them, grouped into 60 x 60 degree macrotiles and 12 x 12 degree blocks (subcatalogs that only group).
- Each item has two assets: `height` (canopy top height, m) and `sd` (predictive standard deviation, m). Both are uint8 COGs in EPSG:4326 at 1/12000 degree, with nodata 255.
- `items.parquet` (stac-geoparquet) indexes every item. Query it rather than crawling the item JSON.
- The asset hrefs point at the Boettiger Lab's copy on `https://s3-west.nrp-nautilus.io/public-land-cover/` (CORS, range reads), not at Source Cooperative. That copy is byte for byte the producer's files.

## Find the tile for a place

```sql
INSTALL spatial; LOAD spatial;
SELECT id, assets.height.href AS height, assets.sd.href AS sd
FROM read_parquet('https://data.source.coop/portolan-mirrors/eth-global-canopy-height/canopy-height-2020/items.parquet')
WHERE bbox.xmin <= 11.6 AND bbox.xmax > 11.6
  AND bbox.ymin <= -0.2 AND bbox.ymax > -0.2;
```

## Read pixels with range requests

Read only the window you need. GDAL fetches the COG header and the blocks that cover the window, not the whole tile.

```python
import rasterio
from rasterio.windows import from_bounds
base = 'https://s3-west.nrp-nautilus.io/public-land-cover/canopy-height-2020'
env = dict(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR')
lon, lat = 11.6, -0.2
with rasterio.Env(**env):
    for layer, name in (('height', 'ETH_GlobalCanopyHeight_10m_2020_S03E009_Map.tif'),
                        ('sd', 'ETH_GlobalCanopyHeight_10m_2020_S03E009_Map_SD.tif')):
        with rasterio.open(f'{base}/{layer}/tiles/{name}') as src:
            w = from_bounds(lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01, src.transform)
            a = src.read(1, window=w, masked=True)
            print(layer, a.shape, 'mean', round(float(a.mean()), 1), 'm')
```
