README for the dataset ETH_GlobalCanopyHeight_10m_2020_version1

The entire folder can be downloaded by clicking on the "Download" button on the libdrive page.

To only download data tiles of specific regions the tile browser tile_index.html can be used. This allows to click on individual tiles on the map to get the corresponding download urls.

GSD: 10m
CRS: EPSG:4326 (geographic latitude/longitude)
Nodata Value: 255

The data is organized as 3x3 degree tiles and saved as cloud optimized geotifs (COG).
There are two map layers: i) canopy top height ii) standard deviation

Canopy top height tiles (total 2651 files):
3deg_cogs/*_Map.tif

Standard deviation tiles (total 2651 files):
3deg_cogs/*_Map_SD.tif

Mosaic vrt files that combine the individual tiles can be used in QGIS etc.
ETH_GlobalCanopyHeight_10m_2020_mosaic_Map.vrt
ETH_GlobalCanopyHeight_10m_2020_mosaic_Map_SD.vrt

CITATION:
Lang, Nico, Walter Jetz, Konrad Schindler, and Jan Dirk Wegner. "A high-resolution canopy height model of the Earth." arXiv preprint arXiv:2204.08322 (2022).


*******************
Output of gdalinfo on a single tile (as an example):

Driver: GTiff/GeoTIFF
Files: 3deg_cogs/ETH_GlobalCanopyHeight_10m_2020_N03E030_Map.tif
Size is 36000, 36000
Coordinate System is:
GEOGCRS["WGS 84",
    DATUM["World Geodetic System 1984",
        ELLIPSOID["WGS 84",6378137,298.257223563,
            LENGTHUNIT["metre",1]]],
    PRIMEM["Greenwich",0,
        ANGLEUNIT["degree",0.0174532925199433]],
    CS[ellipsoidal,2],
        AXIS["geodetic latitude (Lat)",north,
            ORDER[1],
            ANGLEUNIT["degree",0.0174532925199433]],
        AXIS["geodetic longitude (Lon)",east,
            ORDER[2],
            ANGLEUNIT["degree",0.0174532925199433]],
    ID["EPSG",4326]]
Data axis to CRS axis mapping: 2,1
Origin = (30.000000000000000,6.000000000000000)
Pixel Size = (0.000083333333333,-0.000083333333333)
Metadata:
  AREA_OR_POINT=Area
Image Structure Metadata:
  COMPRESSION=LZW
  INTERLEAVE=BAND
  LAYOUT=COG
Corner Coordinates:
Upper Left  (  30.0000000,   6.0000000) ( 30d 0' 0.00"E,  6d 0' 0.00"N)
Lower Left  (  30.0000000,   3.0000000) ( 30d 0' 0.00"E,  3d 0' 0.00"N)
Upper Right (  33.0000000,   6.0000000) ( 33d 0' 0.00"E,  6d 0' 0.00"N)
Lower Right (  33.0000000,   3.0000000) ( 33d 0' 0.00"E,  3d 0' 0.00"N)
Center      (  31.5000000,   4.5000000) ( 31d30' 0.00"E,  4d30' 0.00"N)
Band 1 Block=1024x1024 Type=Byte, ColorInterp=Gray
  NoData Value=255
  Overviews: 18000x18000, 9000x9000, 4500x4500, 2250x2250, 1125x1125, 563x563


