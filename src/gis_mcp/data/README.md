# gis_mcp.data

The **data** package downloads real-world geospatial datasets from external providers — GADM, Copernicus CDS, GBIF, OpenStreetMap, and Microsoft Planetary Computer — and exposes each downloader as an MCP tool.

## Introduction

`gis_mcp.data` is the data-acquisition layer of gisMcp. It answers the question *"where do I get authoritative geodata?"* Rather than asking users to find and download files by hand, an LLM can call a single tool that fetches a domain-specific dataset, saves it into the configured storage root, and returns the path plus metadata. The `data/pipeline` subpackage contains six modules, one per data domain, each wrapping a dedicated third-party library. Use this package at the *start* of a workflow: fetch data, transform it with `ops`, persist intermediates via `store`, and visualize the final result with `maps`.

Every module follows the same contract — inputs are simple types (`str`, `int`, `Optional[str]`), the return value is a JSON-serializable dict with a `status` key (`"success"` or `"error"`), and all output paths are resolved through `store.config.resolve_path()` so files land inside the active storage root.

## Installation / Dependencies

Each pipeline module has its own optional dependency group, so you install only what you use:

```bash
uv pip install "gismcp[vector-boundaries]"        # pygadm
uv pip install "gismcp[climate-grid]"             # cdsapi
uv pip install "gismcp[occurrence-points]"        # pygbif
uv pip install "gismcp[network-graph]"            # osmnx, networkx
uv pip install "gismcp[land-cover-map,imagery-bands]"  # pystac-client, planetary_computer, + friends
uv pip install "gismcp[all]"                      # everything
```

| Module | Extra | Library | Network access |
| --- | --- | --- | --- |
| `vector_boundaries` | `vector-boundaries` | `pygadm` | GADM download |
| `climate_grid` | `climate-grid` | `cdsapi` | CDS API (needs account/API key) |
| `occurrence_points` | `occurrence-points` | `pygbif` | GBIF API (public) |
| `network_graph` | `network-graph` | `osmnx`, `networkx` | OpenStreetMap Overpass |
| `land_cover_map` | `land-cover-map` | `pystac-client`, `planetary_computer`, `rasterio`, `shapely`, `pyproj` | MPC STAC + SAS |
| `imagery_bands` | `imagery-bands` | same as above | MPC STAC + SAS |

A missing extra degrades gracefully: `main.py` imports each module inside a `try/except`, logs a warning with an install hint, and the server still starts without the disabled tools.

## Core Functions

### `vector_boundaries.py`

- **`download_boundaries(region: str, level: int = 1, path: Optional[str] = None) -> Dict[str, Any]`** — function.
  - `region` (`str`, required): country name or code, e.g. `"USA"`, `"United States"`, `"IR"`. Common aliases (`USA`, `UK`, `IR`) are expanded internally.
  - `level` (`int`, default `1`): administrative level — `0`=country, `1`=state/province, `2`=county, and so on.
  - `path` (`Optional[str]`, default `None`): custom output folder; defaults to `<storage>/administrative_boundaries`.
  - Returns `{"status": "success", "file_path": "..."}` with a GeoJSON file named `<region>_adm<level>.geojson`.

### `climate_grid.py`

- **`download_climate_data(variable: str, year: str, month: str, day: str, time: str = "12:00", dataset: str = "reanalysis-era5-single-levels", format: str = "netcdf", path: Optional[str] = None) -> Dict[str, Any]`** — function.
  - `variable` (`str`, required): CDS variable name, e.g. `"2m_temperature"`, `"total_precipitation"`.
  - `year` / `month` / `day` (`str`, required): zero-padded strings, e.g. `"2024"`, `"01"`, `"15"`.
  - `time` (`str`, default `"12:00"`): hour of the retrieval.
  - `dataset` (`str`, default `"reanalysis-era5-single-levels"`): any CDS dataset id.
  - `format` (`str`, default `"netcdf"`): `"netcdf"` or `"grib"`.
  - `path` (`Optional[str]`, default `None`): custom folder; defaults to `<storage>/climate_data`.
  - Requires CDS credentials configured for the `cdsapi` client (see Configuration).

### `occurrence_points.py`

- **`get_species_info(scientific_name: str) -> Dict[str, Any]`** — function; returns GBIF taxonomic backbone information (usage key, rank, accepted name, etc.) for a species.
- **`download_species_occurrences(scientific_name: str, limit: int = 100, path: Optional[str] = None) -> Dict[str, Any]`** — function.
  - `scientific_name` (`str`, required): e.g. `"Puma concolor"`.
  - `limit` (`int`, default `100`): number of occurrence records to fetch.
  - `path` (`Optional[str]`, default `None`): custom folder; defaults to `<storage>/ecology_data`.
  - Saves `<name>_occurrences.json` containing both the species info and the occurrence records.

### `network_graph.py`

- **`download_street_network(place: str, network_type: str = "drive", file_path: str = None, custom_filter: str = None) -> Dict[str, Any]`** — function.
  - `place` (`str`, required): OSMnx place query, e.g. `"Los Angeles, California, USA"`.
  - `network_type` (`str`, default `"drive"`): `"drive"`, `"walk"`, `"bike"`, etc.; ignored when `custom_filter` is set.
  - `file_path` (`str`, default `None`): full GraphML path; otherwise `<storage>/movement_data/<place>_<type>.graphml`.
  - `custom_filter` (`str`, default `None`): raw OSM filter, e.g. `'["highway"~"motorway|trunk|primary"]'`.
- **`calculate_shortest_path(graphml_path: str, origin: tuple, destination: tuple) -> Dict[str, Any]`** — function; loads a saved GraphML, snaps both `(lat, lon)` points to the nearest nodes, and returns the shortest path by the `length` edge weight as a list of node ids.

### `land_cover_map.py`

- **`download_worldcover(year: int = 2021, collection: Optional[str] = None, asset_key: str = "map", bbox: Optional[str] = None, geometry_geojson: Optional[str] = None, out_crs: Optional[str] = "EPSG:4326", filename: Optional[str] = None, path: Optional[str] = None) -> Dict[str, Any]`** — function.
  - `year` (`int`, default `2021`): WorldCover product year (`2020`, `2021`, `2023`).
  - `collection` / `asset_key`: STAC collection id (default `"esa-worldcover"`) and asset key (default `"map"`).
  - `bbox` (`Optional[str]`, default `None`): `"minx,miny,maxx,maxy"` in WGS84.
  - `geometry_geojson` (`Optional[str]`, default `None`): GeoJSON geometry string for precise clipping.
  - `out_crs` (`Optional[str]`, default `"EPSG:4326"`): output CRS for the clipped raster.
  - `filename` / `path`: output name (auto-generated `<worldcover>_<year>_<item>.tif`) and folder (default `<storage>/land_products`).
- **`compute_s2_ndvi(datetime: str = "2024-07-01/2024-07-15", cloud_cover_lt: Optional[int] = 20, bbox: Optional[str] = None, geometry_geojson: Optional[str] = None, out_crs: Optional[str] = "EPSG:4326", filename: Optional[str] = None, path: Optional[str] = None) -> Dict[str, Any]`** — function; picks the least-cloudy Sentinel-2 L2A item in the time window, computes `(NIR - RED) / (NIR + RED)` from bands B08/B04, and writes a float32 single-band NDVI GeoTIFF.

### `imagery_bands.py`

- **`download_satellite_imagery(collection: str = "sentinel-2-l2a", assets: Union[List[str], str] = ("B04", "B03", "B02"), datetime: str = "2024-01-01/2024-12-31", cloud_cover_lt: Optional[int] = 20, bbox: Optional[str] = None, geometry_geojson: Optional[str] = None, out_crs: Optional[str] = None, filename: Optional[str] = None, path: Optional[str] = None) -> Dict[str, Any]`** — function.
  - `assets`: list of asset keys, or a comma-separated string, e.g. `["B04", "B03", "B02"]` or `"B04,B03,B02"`; defaults to RGB.
  - `datetime`: STAC interval, e.g. `"2024-06-01/2024-06-30"`.
  - `cloud_cover_lt`: max `eo:cloud_cover`; `None` disables the filter.
  - `bbox` / `geometry_geojson`: ROI — bbox crops by window, geometry clips precisely.
  - `out_crs`: target CRS; `None` keeps the source asset CRS.
  - Writes a multi-band GeoTIFF (`count == len(assets)`); missing assets are skipped and reported in the response.

## Usage Examples

### 1. Administrative boundaries (national-level fetch)

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "download_boundaries",
            {"region": "USA", "level": 1},
        )
        print(r.content[0].text)
        # {"status": "success", "file_path": ".../administrative_boundaries/USA_adm1.geojson"}

asyncio.run(main())
```

### 2. Street network for routing (custom OSM filter)

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "download_street_network",
            {
                "place": "Los Angeles, California, USA",
                "custom_filter": '["highway"~"motorway|trunk|primary"]',
            },
        )
        print(r.content[0].text)
        # {"status": "success", "file_path": ".../movement_data/LA_..._custom.graphml"}

        sp = await client.call_tool(
            "calculate_shortest_path",
            {
                "graphml_path": ...,     # path from the previous call
                "origin": (34.05, -118.24),
                "destination": (34.09, -118.40),
            },
        )
        print(sp.content[0].text)        # {"status": "success", "path": [node, ..., node]}

asyncio.run(main())
```

### 3. Sentinel-2 RGB composite clipped by GeoJSON

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

GEOJSON = '{"type": "Polygon", "coordinates": [[[-122.5, 37.5], [-122.0, 37.5], [-122.0, 38.0], [-122.5, 38.0], [-122.5, 37.5]]]}'

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "download_satellite_imagery",
            {
                "collection": "sentinel-2-l2a",
                "assets": ["B04", "B03", "B02"],
                "datetime": "2024-06-01/2024-06-30",
                "cloud_cover_lt": 10,
                "geometry_geojson": GEOJSON,
                "out_crs": "EPSG:4326",
            },
        )
        print(r.content[0].text)

asyncio.run(main())
```

### 4. ESA WorldCover land use for an area of interest

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "download_worldcover",
            {
                "year": 2021,
                "bbox": "-122.5,37.5,-122.0,38.0",   # minx,miny,maxx,maxy
                "out_crs": "EPSG:32610",             # UTM zone 10N, meters
                "filename": "sf_worldcover_2021.tif",
            },
        )
        print(r.content[0].text)
        # {"status": "success", "file_path": ".../land_products/sf_worldcover_2021.tif", ...}

asyncio.run(main())
```

### 5. NDVI from Sentinel-2 with a cloud filter

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "compute_s2_ndvi",
            {
                "datetime": "2024-07-01/2024-07-15",
                "cloud_cover_lt": 20,
                "bbox": "-122.5,37.5,-122.0,38.0",
                "out_crs": "EPSG:4326",
            },
        )
        print(r.content[0].text)
        # {"status": "success", "file_path": ".../land_products/s2_ndvi_...tif", "assets": ["B08","B04"]}

asyncio.run(main())
```

### 6. Species occurrences and taxonomy

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        info = await client.call_tool("get_species_info", {"scientific_name": "Puma concolor"})
        print(info.content[0].text)

        occ = await client.call_tool(
            "download_species_occurrences",
            {"scientific_name": "Puma concolor", "limit": 500},
        )
        print(occ.content[0].text)

asyncio.run(main())
```

### 7. ERA5 climate grid

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "download_climate_data",
            {
                "variable": "2m_temperature",
                "year": "2024",
                "month": "01",
                "day": "15",
                "time": "12:00",
                "format": "netcdf",
            },
        )
        print(r.content[0].text)
        # {"status": "success", "file_path": ".../climate_data/reanalysis-..._20240115.nc"}

asyncio.run(main())
```

## Advanced Use Cases

### Chained workflow: fetch → transform → visualize

The real power of the package is composing with `ops` and `maps`. Fetch a city boundary, buffer it, and render a map in one session:

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        # 1. boundaries -> GeoJSON
        b = await client.call_tool("download_boundaries", {"region": "IR", "level": 0})
        # 2. read it into a GeoDataFrame preview via ops
        info = await client.call_tool("download_boundaries_ops" if False else "download_boundaries", {"region": "IR"})
        # 3. buffer the geometry with shapely_ops
        buf = await client.call_tool("buffer", {"geometry": "POINT(51.4 35.7)", "distance": 0.1})
        # 4. visualize the buffer
        mp = await client.call_tool("create_map", {
            "layers": [{"data": buf_geometry_wkt, "style": {"color": "blue"}}],
            "filename": "tehran_buffer",
        })
        print(mp.content[0].text)

asyncio.run(main())
```

(Extract the `geometry` field from each tool's response and feed it as the next tool's `geometry`/`data` argument; the dicts are JSON-serializable by design.)

### Spatial index of downloaded layers using `store` metadata

Every tool returns a `file_path` under the storage root. Combine with `store.list_files` (HTTP mode) or `store` adapter directly to keep an inventory:

```python
from gis_mcp.store.config import get_storage_adapter
adapter = get_storage_adapter()
for entry in adapter.list_dir("land_products"):
    print(entry.name, entry.type, entry.size)   # built from downloaded products
```

## Configuration

- **Storage root**: all `path` defaults resolve through `store.config.resolve_path()` — see the `store` README for environment variables (`GIS_MCP_STORAGE_PATH`, `GIS_MCP_STORAGE_CONFIG`) and CLI flags (`--storage-path`, `--storage-config`).
- **CDS credentials** (`cdsapi`): requires a `.cdsapirc` file in your home directory with `url`, `key`, and your CDS account; the download fails with an auth error otherwise.
- **Planetary Computer** (`planetary_computer`): the STAC tools sign asset URLs automatically with `pc.sign()`; no API key is needed for public collections, but network access to `planetarycomputer.microsoft.com` is required.
- **OSMnx**: fetches from OpenStreetMap; large regions may take minutes and are subject to OSM usage policy.
- **Default subdirectories**: `administrative_boundaries`, `climate_data`, `ecology_data`, `movement_data`, `land_products`, `satellite_imagery` — all under the storage root.

## Error Handling & Edge Cases

Every public tool returns `{"status": "error", "message": "..."}` instead of raising, so the MCP client always receives parsable JSON. Known edge cases:

- **Missing dependency**: the module-level import guard reports `ImportError` with an install hint; the tool refuses with a clear message.
- **ROI without intersection**: STAC tools raise `RuntimeError("ROI does not intersect asset...")`, caught and returned as an error message — check your `bbox`/`geometry` lies inside the asset footprint.
- **Empty STAC results**: search widens the date window automatically; if still empty, you get "No items found" — loosen `datetime` or remove `cloud_cover_lt`.
- **CDS failures**: authentication or quota errors surface as the cdsapi exception text in `message`.
- **Islands in routing**: `calculate_shortest_path` raises if the `origin`/`destination` cannot be snapped to connected components.

## Related Modules

See [`../ops/README.md`](../ops/README.md) to transform downloaded data, [`../maps/README.md`](../maps/README.md) to render it, and [`../store/README.md`](../store/README.md) for the storage root and path resolution all outputs share.

## Contributing

Add a new data source by creating a module in `data/pipeline/`, decorating its tools with `@gis_mcp.tool()`, and registering the optional dependency in `pyproject.toml` (both the standalone extra and the `all` group). Add the module import to the guarded block in `main.py`. Run `pytest tests/` from the project root; network-dependent tools require live services and are best verified manually.