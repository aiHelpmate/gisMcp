# gis_mcp.ops

The **ops** package wraps five GIS libraries — Shapely, PyProj, GeoPandas, Rasterio, and PySAL — as a comprehensive set of MCP tools for vector geometry, CRS math, raster processing, and spatial statistics.

## Introduction

`gis_mcp.ops` is the analytical core of gisMcp. Where `data` fetches information and `maps` renders it, `ops` is where geometry and rasters are actually *worked on*: buffering polygons, reprojecting coordinates, clipping rasters, dissolving census blocks, or running Getis-Ord statistics. The package is organized as one module per library so that a caller who knows the data type knows where to look — `shapely_ops` for in-memory WKT geometry, `pyproj_ops` for coordinate systems, `geopandas_ops` for tabular vector files, `rasterio_ops` for grids, `pysal_ops` for inference. Every function is a registered MCP tool taking plain JSON inputs and returning JSON, which lets an LLM chain operations without a Python runtime.

All 86 tools share the same I/O contract: inputs are scalar strings, numbers, lists, or WKT; outputs are dicts with a `status` field; file-writing tools resolve their `output_path` through `store.config.resolve_path()` into the configured storage root.

## Installation / Dependencies

No extras — every dependency is in the core install:

```bash
uv pip install gismcp
```

| Module | Backing library | Tool count |
| --- | --- | --- |
| `shapely_ops` | `shapely>=2.1.0` | 29 |
| `pyproj_ops` | `pyproj>=3.7.1` | 11 |
| `geopandas_ops` | `geopandas==1.1.1`, `pandas` | 11 |
| `rasterio_ops` | `rasterio==1.3.9`, `numpy`, `scipy` | 18 |
| `pysal_ops` | `libpysal`, `esda`, `spreg`, `giddy`, `geopandas` | 18 |

Heavy libraries (`pyproj`, `rasterio`, `esda`, `scipy`, `libpysal`) are imported *inside* functions, so module import stays fast and the server starts even if one optional stack is broken.

## Core Functions — `shapely_ops` (WKT geometry)

All geometry tools accept and return **WKT strings**. `geometry` inputs are polygons, lines, or points; `geometries` variants accept lists.

- **`buffer(geometry: str, distance: float, resolution: int = 16, join_style: int = 1, mitre_limit: float = 5.0, single_sided: bool = False) -> Dict[str, Any]`** — dilate/erode a geometry by `distance`. `join_style`: 1=round, 2=mitre, 3=bevel. `single_sided=True` buffers only one side of a line.
- **`intersection(geometry1: str, geometry2: str)` / `union(geometry1, geometry2)` / `difference(geometry1, geometry2)` / `symmetric_difference(geometry1, geometry2)`** — boolean set operations on two WKT geometries.
- **`convex_hull(geometry)` / `envelope(geometry)` / `minimum_rotated_rectangle(geometry)`** — derived hulls and bounding forms.
- **`get_centroid(geometry)` / `get_bounds(geometry)` / `get_coordinates(geometry)` / `get_geometry_type(geometry)`** — property extraction; `get_bounds` returns `[minx, miny, maxx, maxy]`.
- **`rotate_geometry(geometry, angle: float, origin: str = "center", use_radians: bool = False)` / `scale_geometry(geometry, xfact: float, yfact: float, origin: str = "center")` / `translate_geometry(geometry, xoff: float, yoff: float, zoff: float = 0.0)`** — affine transforms; `origin` accepts `"center"`, `"centroid"`, a point or coordinate pair.
- **`triangulate_geometry(geometry)`** — returns list of triangle WKTs; **`voronoi(geometry)`** — returns a single Voronoi-divided geometry; **`unary_union_geometries(geometries: List[str])`** — dissolves a list into one geometry.
- **`get_length(geometry)` / `get_area(geometry)`** — Euclidean measures (units = CRS units of the input, no CRS on plain WKT).
- **`is_valid(geometry)` / `make_valid(geometry)` / `simplify(geometry, tolerance: float, preserve_topology: bool = True)`** — validity inspection and repair.
- **`snap_geometry(geometry1, geometry2, tolerance: float)`** — snaps first geometry onto second; **`nearest_point_on_geometry(geometry1, geometry2)`** — nearest point on geometry2 to geometry1.
- **`normalize_geometry(geometry)`** — canonical ordering of coordinates.
- **`geometry_to_geojson(geometry)` / `geojson_to_geometry(geojson: Dict)`** — WKT ↔ GeoJSON dict conversion.

## Core Functions — `pyproj_ops` (CRS)

- **`transform_coordinates(coordinates: List[float], source_crs: str, target_crs: str) -> Dict[str, Any]`** — transform `[x, y]` from one CRS string (e.g. `"EPSG:4326"`, `"EPSG:32618"`) to another, always-xy order.
- **`project_geometry(geometry: str, source_crs: str, target_crs: str)`** — reproject a WKT geometry.
- **`get_crs_info(crs: str)`** — name, type, datum, ellipsoid, axis info, area of use for a CRS.
- **`get_available_crs()`** — up to the first 100 EPSG codes with names/types.
- **`get_utm_zone(coordinates: List[float])` / `get_utm_crs(coordinates: List[float])`** — zone number / full CRS string for a `[lon, lat]` point.
- **`get_geocentric_crs(coordinates)`** — returns EPSG:4978 (WGS 84 geocentric) for a point.
- **`get_geod_info(ellps: str = "WGS84", a=None, b=None, f=None)`** — ellipsoid parameters returned as a `pyproj.Geod`.
- **`calculate_geodetic_distance(point1: List[float], point2: List[float], ellps: str = "WGS84")`** — forward/back azimuths + great-circle distance in meters.
- **`calculate_geodetic_point(start_point: List[float], azimuth: float, distance: float, ellps: str = "WGS84")`** — destination point given bearing and distance (forward geodetic problem).
- **`calculate_geodetic_area(geometry: str, ellps: str = "WGS84")`** — ellipsoidal polygon area in square meters (unlike the planar `shapely_ops` area).

## Core Functions — `geopandas_ops` (vector files)

File-based tools take paths and write outputs via `resolve_path`.

- **`read_file_gpd(file_path: str)`** — reads any GeoPandas-readable format (shapefile, GeoJSON, GPKG); returns columns, dtypes, row count, CRS, total bounds, and a 5-row preview with WKT geometry.
- **`append_gpd(shapefile1_path: str, shapefile2_path: str, output_path: str)`** — vertical concatenation with automatic CRS alignment.
- **`merge_gpd(shapefile1_path: str, shapefile2_path: str, output_path: str)`** — attribute (database-style) join on common columns; geometry comes from the left file.
- **`overlay_gpd(gdf1_path: str, gdf2_path: str, how: str = "intersection", output_path: str = None)`** — spatial overlay: `"intersection"`, `"union"`, `"identity"`, `"symmetric_difference"`, `"difference"`.
- **`dissolve_gpd(gdf_path: str, by: str = None, output_path: str = None)`** — aggregate geometries by an attribute column.
- **`explode_gpd(gdf_path: str, output_path: str = None)`** — split multi-part geometries into single parts.
- **`clip_vector(gdf_path: str, clip_path: str, output_path: str = None)`** — clip features by a masking geometry layer.
- **`sjoin_gpd(left_path: str, right_path: str, how: str = "inner", predicate: str = "intersects", output_path: str = None)`** — spatial join with `"intersects"`, `"within"`, `"contains"`, etc.
- **`sjoin_nearest_gpd(left_path: str, right_path: str, how: str = "left", max_distance: float = None, output_path: str = None)`** — nearest-neighbor spatial join.
- **`point_in_polygon(points_path: str, polygons_path: str, output_path: str = None)`** — `"within"` predicate join, points × polygons.
- **`write_file_gpd(gdf_path: str, output_path: str, driver: str = None)`** — re-export to any OGR driver (e.g. `"ESRI Shapefile"`, `"GeoJSON"`, `"GPKG"`).

## Core Functions — `rasterio_ops` (grids)

- **`metadata_raster(path_or_url: str)`** — driver, size, band count, dtypes, bounds, CRS, transform; accepts local paths *or* HTTPS URLs.
- **`get_raster_crs(path_or_url: str)`** — PROJ.4 dict + WKT of the raster CRS.
- **`clip_raster_with_shapefile(raster_path_or_url: str, shapefile_path: str, destination: str)`** — mask by polygon layer with automatic CRS transform; writes GTiff.
- **`resample_raster(source: str, scale_factor: float, resampling: str, destination: str)`** — resize by factor (`0.5` halves, `2.0` doubles); `resampling` ∈ `nearest`, `bilinear`, `cubic`, etc.
- **`reproject_raster(source: str, target_crs: str, destination: str, resampling: str = "nearest")`** — CRS reprojection with multi-strategy EPSG detection (defensive against PROJ database conflicts).
- **`extract_band(source: str, band_index: int, destination: str)`** — pull one 1-based band out as a single-band GeoTIFF.
- **`raster_band_statistics(source: str)`** — per-band min/max/mean/std using masked arrays for NoData.
- **`raster_histogram(source: str, bins: int = 256)`** — per-band histogram.
- **`tile_raster(source: str, tile_size: int, destination_dir: str)`** — split into square tiles.
- **`compute_ndvi(source: str, red_band_index: int, nir_band_index: int, destination: str)`** — vegetation index.
- **`raster_algebra(raster1: str, raster2: str, band_index: int, operation: str, destination: str)`** — `"add"` or `"subtract"` on one band, auto-aligning mismatched rasters.
- **`concat_bands(folder_path: str, destination: str)`** — stack single-band .tif files into one multi-band raster, auto-aligning.
- **`weighted_band_sum(source: str, weights: List[float], destination: str)`** — weighted blend; weights must sum to 1.
- **`zonal_statistics(raster_path: str, vector_path: str, stats: list = None)`** — polygon-zone summaries (`"mean"`, `"min"`, `"max"`, `"std"`).
- **`reclassify_raster(raster_path: str, reclass_map: dict, output_path: str)`** — value remapping via `{old: new}`.
- **`focal_statistics(raster_path: str, statistic: str, size: int = 3, output_path: str = None)`** — moving-window mean/min/max/std (via `scipy.ndimage`).
- **`hillshade(raster_path: str, azimuth: float = 315, angle_altitude: float = 45, output_path: str = None)`** — shaded relief from a DEM.
- **`write_raster(array: list, reference_raster: str, output_path: str, dtype: str = None)`** — write a numpy array using a reference raster's georeferencing.

## Core Functions — `pysal_ops` (spatial statistics)

Global statistics take `(shapefile_path, dependent_var, target_crs="EPSG:4326", distance_threshold=100000)` and share a common loader (`pysal_load_data`) that builds distance-band weights, converting meters to degrees for EPSG:4326.

- **`getis_ord_g(...)` / `morans_i(...)` / `gearys_c(...)` / `gamma_statistic(...)`** — global autocorrelation with `G`/`I`/`C`/`Gamma`, p-value and z-score.
- **`moran_local(...)` / `getis_ord_g_local(...)` / `join_counts_local(...)`** — local statistics; arrays converted to lists, islands handled via KNN fallback.
- **`join_counts(...)`** — global binary join counts for 0/1 data.
- **`adbscan(shapefile_path: str, dependent_var=None, target_crs="EPSG:4326", distance_threshold=100000, eps: float = 0.1, min_samples: int = 5)`** — adaptive DBSCAN clustering on coordinates.
- **`weights_from_shapefile(shapefile_path: str, contiguity: str = "queen", id_field=None)`** — build Queen/Rook weights with neighbor/weights previews.
- **`distance_band_weights(data_path: str, threshold: float, binary: bool = True, id_field=None)`** — distance-band weights, numpy-safe previews.
- **`knn_weights(data_path: str, k: int, id_field=None)`** — k-nearest-neighbor weights.
- **`build_transform_and_save_weights(data_path: str, method: str = "queen", id_field=None, threshold=None, k=None, binary: bool = True, transform_type=None, output_path: str = "weights.gal", format: str = "gal", overwrite: bool = False)`** — full weights pipeline with `.gal`/`.gwt` export.
- **`build_and_transform_weights(data_path: str, method: str = "queen", id_field=None, threshold=None, k=None, binary: bool = True, transform_type: str = "r")`** — weights + row standardization in one step.
- **`ols_with_spatial_diagnostics_safe(data_path: str, y_field: str, x_fields: List[str], weights_path=None, weights_method: str = "queen", id_field=None, threshold=None, k=None, binary: bool = True)`** — OLS with Moran residual diagnostics (`spreg`).
- **`spatial_markov(shapefile_path: str, value_columns, target_crs="EPSG:4326", weights_method="queen", distance_threshold=100000, k: int = 5, m: int = 5, fixed: bool = True, permutations: int = 0, relative: bool = True, drop_na: bool = True, fill_empty_classes: bool = True)`** — giddy spatial Markov transition probabilities for a panel.
- **`dynamic_lisa(shapefile_path: str, value_columns, target_crs="EPSG:4326", weights_method="queen", distance_threshold=100000, k: int = 8, permutations: int = 99, alternative: str = "two.sided", relative: bool = True, drop_na: bool = True)`** — directional LISA (Rose) sectors with permutation inference.
- **`gm_lag(shapefile_path: str, y_col, x_cols, target_crs="EPSG:4326", weights_method="queen", distance_threshold=100000, w_lags: int = 1, lag_q: bool = True, yend_cols=None, q_cols=None, robust=None, hac_bandwidth=None, spat_diag: bool = True, sig2n_k: bool = False, drop_na: bool = True)`** — GMM spatial-lag regression (`spreg.GM_Lag`), configurable IV/GMM instruments.

## Usage Examples

### 1. Buffer a point and read back the WKT

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool("buffer", {"geometry": "POINT(10 20)", "distance": 2.5})
        print(r.content[0].text)
        # {"status": "success", "geometry": "POLYGON ((12.5 20, ...))", "message": "..."}

asyncio.run(main())
```

### 2. Reproject coordinates from WGS84 to UTM

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "transform_coordinates",
            {"coordinates": [51.4, 35.7], "source_crs": "EPSG:4326", "target_crs": "EPSG:32639"},
        )
        print(r.content[0].text)
        # {"status": "success", "coordinates": [x, y], ...}

asyncio.run(main())
```

### 3. Clip a raster by a shapefile

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "clip_raster_with_shapefile",
            {
                "raster_path_or_url": "https://example.com/dem.tif",
                "shapefile_path": "/data/aoi.shp",
                "destination": "/data/clipped.tif",
            },
        )
        print(r.content[0].text)

asyncio.run(main())
```

### 4. Spatial join: count services inside neighborhoods

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "sjoin_gpd",
            {
                "left_path": "/data/neighborhoods.shp",
                "right_path": "/data/schools.shp",
                "how": "inner",
                "predicate": "contains",
            },
        )
        print(r.content[0].text)

asyncio.run(main())
```

### 5. Global Moran's I on a shapefile attribute

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "morans_i",
            {
                "shapefile_path": "/data/census.shp",
                "dependent_var": "INCOME",
                "target_crs": "EPSG:4326",
                "distance_threshold": 50000,
            },
        )
        print(r.content[0].text)
        # {"status": "success", "result": {"I": ..., "p_value": ..., "z_score": ...}, ...}

asyncio.run(main())
```

### 6. Geodesic distance between two cities (meters, not planar)

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "calculate_geodetic_distance",
            {"point1": [-118.24, 34.05], "point2": [-74.00, 40.71]},
        )
        print(r.content[0].text)
        # {"status": "success", "distance": 3940000.0, "unit": "meters", ...}

asyncio.run(main())
```

## Advanced Use Cases

### Chained processing: clip → reclassify → focal filter

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        clip = await client.call_tool("clip_raster_with_shapefile", {
            "raster_path_or_url": "/data/landuse.tif",
            "shapefile_path": "/data/aoi.shp",
            "destination": "intermediate/clipped.tif",
        })
        rec = await client.call_tool("reclassify_raster", {
            "raster_path": clip.output_path_or_none,
            "reclass_map": {"1": 0, "2": 0, "3": 1},   # keep only class 3
            "output_path": "intermediate/reclassed.tif",
        })
        focal = await client.call_tool("focal_statistics", {
            "raster_path": reclassed_path,
            "statistic": "mean",
            "size": 5,
        })
        print(focal.content[0].text)

asyncio.run(main())
```

(Chaining works by passing each tool's returned `file_path`/`output_path` into the next input; all responses are JSON.)

### Geodetic measurement pipeline with mixed CRS

Fetch a UTM CRS for a point, buffer in meters, then compute true area:

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        utm = await client.call_tool("get_utm_crs", {"coordinates": [51.4, 35.7]})
        # -> EPSG:32639 style CRS string
        buf = await client.call_tool("buffer", {
            "geometry": "POINT(51.4 35.7)",
            "distance": 0.2,                 # planar units (degrees here)
        })
        area = await client.call_tool("calculate_geodetic_area", {"geometry": buf_geometry_wkt})
        print(area.content[0].text)          # square meters on the ellipsoid

asyncio.run(main())
```

### Full spatial regression with weights

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        w = await client.call_tool("weights_from_shapefile", {
            "shapefile_path": "/data/housing.shp",
            "contiguity": "queen",
            "id_field": "FID",
        })
        ols = await client.call_tool("ols_with_spatial_diagnostics_safe", {
            "data_path": "/data/housing.shp",
            "y_field": "PRICE",
            "x_fields": ["SQFT", "AGE", "DIST_CBD"],
            "weights_method": "queen",
        })
        lag = await client.call_tool("gm_lag", {
            "shapefile_path": "/data/housing.shp",
            "y_col": "PRICE",
            "x_cols": ["SQFT", "AGE"],
            "weights_method": "queen",
            "robust": "white",
        })
        print(lag.content[0].text)           # beta, z_stats, pseudo_r2, ak_test...

asyncio.run(main())
```

## Configuration

`ops` modules read no environment variables of their own. All file outputs are resolved through `store.config.resolve_path()`, which obeys the storage configuration (see the `store` README) — `GIS_MCP_STORAGE_PATH` / `--storage-path`, or `GIS_MCP_STORAGE_CONFIG` / `--storage-config` for GCS. `reproject_raster` performs defensive EPSG extraction through multiple fallbacks (`to_epsg()` → pyproj WKT parse → raw `data` dict) specifically to survive PROJ database conflicts on some platforms.

## Error Handling & Edge Cases

- **Return convention**: most tools return `{"status": "error", "message": "..."}`; the utility tools in `shapely_ops` (`snap_geometry`, etc.) are the only ones that embed errors in the same shape. A minority raise `ValueError` with descriptive text that propagates to the MCP client.
- **CRS mismatch**: `geopandas_ops` auto-reprojects (`to_crs`) inputs before overlay/join; `rasterio_ops` auto-aligns mismatched rasters in `raster_algebra`/`concat_bands`.
- **Islands in PySAL**: when distance weights isolate rows, local-statistic tools fall back to KNN and otherwise report "All units are islands"; increase `distance_threshold` or switch `weights_method`.
- **Empty reprojection / crop**: raster tools raise `RuntimeError` on 0×0 windows rather than failing cryptically in GDAL.
- **NoData**: masked reads (`raster_band_statistics`, `raster_histogram`) exclude NoData automatically; `write_raster` preserves the reference profile's dtype unless overridden.

## Related Modules

Fetch inputs with [`../data/README.md`](../data/README.md), render outputs with [`../maps/README.md`](../maps/README.md), and persist files with [`../store/README.md`](../store/README.md).

## Contributing

Add operations to the matching `*_ops.py` module, decorate with `@gis_mcp.tool()`, and list the tool in the module's `gis://operations/...` resource so LLMs discover it. Keep function-level imports for heavy libraries. Each tool should accept plain types and return a JSON-safe dict. Tests live in `tests/test_*_functions.py` — add a case for any new tool and run `pytest tests/`.