# gis_mcp.maps

The **maps** package renders geospatial data as static images (Matplotlib) and interactive web maps (Folium), both exposed as MCP tools.

## Introduction

`gis_mcp.maps` is the visualization layer of gisMcp. After `data` has fetched source layers and `ops` has transformed them, `maps` turns the result into something a human — or an LLM summarizing for a human — can actually look at. Two complementary tools cover the standard output forms: `create_map` produces print-quality static images (PNG/PDF/JPG) from mixed vector and raster layers, and `create_web_map` produces self-contained interactive HTML maps with layer controls, tooltips, legends, and minimaps. Both accept the same flexible layer schema, so you can plot shapefiles, GeoJSON, WKT geometry, coordinate lists, or in-memory GeoDataFrames interchangeably.

## Installation / Dependencies

The `maps` extra adds Folium; Matplotlib and GeoPandas ship with the core install:

```bash
uv pip install "gismcp[maps]"
```

`create_map` requires only the core stack (Matplotlib + GeoPandas + Rasterio). `create_web_map` requires Folium; the module imports `folium.plugins.ScaleBar` defensively so it still works on older Folium versions, and `main.py` wraps the whole module in a try/except, logging a hint if the extra is missing.

## Core Functions

### `create_map(layers: List[Dict[str, Any]], filename: str = "map", filetype: str = "png", title: str = None, show_grid: bool = True, add_legend: bool = True, output_dir: str = "outputs") -> Dict[str, Any]`

Render a static map from one or more layers. Layer dicts are `{"data": ..., "style": {...}}`.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `layers` | `List[Dict]` | required | Each item is `{"data": <layer>, "style": {...}}`; `data` may be a path (`*.shp`, `*.geojson`, `*.tif`), a WKT string (any other string), a `GeoDataFrame`, or a coordinate list (1→Point, 2→LineString, ≥3→Polygon). |
| `style` (inside layer) | `Dict` | `{}` | Passed to the plotting call — e.g. `color`, `edgecolor`, `alpha`, `column` (attribute to shade by) — plus `label` which is popped and used for the legend. |
| `filename` | `str` | `"map"` | Basename without extension. |
| `filetype` | `str` | `"png"` | `"png"`, `"pdf"`, `"jpg"`, `"svg"` — anything Matplotlib's `savefig` supports. |
| `title` | `str / None` | `None` | Map title drawn above the axes. |
| `show_grid` | `bool` | `True` | Dashed gridlines on the axes. |
| `add_legend` | `bool` | `True` | Auto-legend from layer labels (only when labels exist). |
| `output_dir` | `str` | `"outputs"` | Resolved via `resolve_path` against the storage root. |

Raster layers (`.tif`) are drawn with `rasterio.plot.show` and the remaining `style` kwargs; vector layers are plotted with GeoPandas' `plot`.

**Returns**: `{"status": "success", "message": "...", "output_path": "<abs path>"}` or `{"status": "error", "message": "create_map failed: ..."}`.

### `create_web_map(layers, filename: str = "map.html", title: str = "My Map", output_dir: str = "outputs", show_grid: bool = True, add_legend: bool = True, basemap: str = "OpenStreetMap", add_minimap: bool = True)`

Render an interactive Leaflet map (via Folium) and save as HTML.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `layers` | `List[Dict]` | required | `{"data": path|WKT|GeoDataFrame, "style": {...}}`. |
| `style.column` | `str` | — | Attribute used for per-feature coloring; color mapped via `cmap`. |
| `style.cmap` | `str` | `"tab20"` | Matplotlib colormap name; values are sampled per unique column value. |
| `style.color` | `str` | `"blue"` | Solid fill color when `column` is not used. |
| `style.label` | `str` | `"Layer"` | Display name in the layer control and legend. |
| `filename` | `str` | `"map.html"` | Full output filename (keep `.html`). |
| `title` | `str` | `"My Map"` | Floating title overlay on the map. |
| `output_dir` | `str` | `"outputs"` | Resolved via the storage root. |
| `show_grid` | `bool` | `True` | Enables lat/lng popup; adds a `ScaleBar` bottom-left when available. |
| `add_legend` | `bool` | `True` | HTML legend listing layer labels/colors. |
| `basemap` | `str` | `"OpenStreetMap"` | Any Folium tile layer, e.g. `"CartoDB positron"`, `"Stamen Terrain"`. |
| `add_minimap` | `bool` | `True` | Collapsible `MiniMap` widget bottom-right. |

**Returns**: same `{"status", "message", "output_path"}` contract as `create_map`.

## Usage Examples

### 1. Static map from a WKT polygon

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "create_map",
            {
                "layers": [
                    {"data": "POLYGON((0 0, 0 5, 5 5, 5 0, 0 0))",
                     "style": {"color": "lightblue", "edgecolor": "black", "label": "site"}},
                ],
                "filename": "site_boundary",
                "title": "Proposed Site",
            },
        )
        print(r.content[0].text)
        # {"status": "success", "output_path": ".../outputs/site_boundary.png"}

asyncio.run(main())
```

### 2. Mixed vector + raster layers

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "create_map",
            {
                "layers": [
                    {"data": "/data/dem.tif", "style": {}},
                    {"data": "/data/roads.shp", "style": {"color": "red", "label": "roads"}},
                    {"data": "/data/schools.shp", "style": {"color": "black", "markersize": 20, "label": "schools"}},
                ],
                "filename": "study_area",
                "filetype": "pdf",
            },
        )
        print(r.content[0].text)

asyncio.run(main())
```

### 3. Interactive map with per-feature coloring

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "create_web_map",
            {
                "layers": [
                    {"data": "/data/regions.geojson",
                     "style": {"column": "NAME_1", "cmap": "tab20", "label": "Regions"}},
                ],
                "title": "Administrative Regions",
                "basemap": "CartoDB positron",
                "add_minimap": True,
            },
        )
        print(r.content[0].text)
        # {"status": "success", "output_path": ".../outputs/map.html"}

asyncio.run(main())
```

### 4. Interactive map with a solid-style layer and custom tiles

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "create_web_map",
            {
                "layers": [
                    {"data": "/data/parks.geojson",
                     "style": {"color": "green", "label": "Parks"}},
                ],
                "basemap": "Stamen Terrain",
                "add_legend": True,
                "show_grid": True,
            },
        )
        print(r.content[0].text)

asyncio.run(main())
```

### 5. Coordinate-list polygon (no file needed)

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool(
            "create_map",
            {
                "layers": [
                    {"data": [[-122.5, 37.5], [-122.0, 37.5], [-122.0, 38.0], [-122.5, 38.0]],
                     "style": {"color": "orange", "alpha": 0.6, "label": "AOI"}},
                ],
                "filename": "aoi_from_coords",
                "show_grid": True,
            },
        )
        print(r.content[0].text)

asyncio.run(main())
```

### 6. Chained: fetch → buffer → map

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        buf = await client.call_tool("buffer", {"geometry": "POINT(51.4 35.7)", "distance": 0.5})
        # pull the WKT out of the JSON response and feed it straight to maps
        wkt = json.loads(buf.content[0].text)["geometry"]
        r = await client.call_tool(
            "create_map",
            {"layers": [{"data": wkt, "style": {"color": "green", "label": "buffer"}}],
             "filename": "isochrone_style_buffer"},
        )
        print(r.content[0].text)

import json
asyncio.run(main())
```

## Advanced Use Cases

### Capturing the tool schema for programmatic layer building

Every layer dict is validated at runtime; the tool signatures double as documentation for code generators:

```python
schema = {
    "layers": [
        {"data": "<path|WKT|coords|GeoDataFrame>", "style": {"color": "blue", "label": "..."}},
        {"data": "<path.tif>", "style": {"cmap": "viridis"}},   # raster passthrough
    ],
}
```

### Headless / CI-safe rendering

When running inside a Docker container or CI (no display), force the Agg backend before any `create_map` call:

```python
import matplotlib
matplotlib.use("Agg")
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool("create_map", {"layers": [], "filename": "empty_legend_probe"})
        print(r.content[0].text)   # validates plumbing with zero layers

asyncio.run(main())
```

### Serving the HTML output through the storage HTTP endpoints

Because `maps` writes into the storage root, an HTML map written in HTTP/SSE mode is immediately servable:

```python
# after create_web_map returns output_path under the storage root:
url = f"http://{host}:{port}/storage/download?path=outputs/map.html"
# the file is streamed back as a download
```

## Configuration

The only shared setting is the output directory, resolved via `store.config.resolve_path()` — honoring `GIS_MCP_STORAGE_PATH` / `--storage-path` (see the `store` README). `create_web_map`'s `basemap` names a Folium tile provider; the built-in ones (`OpenStreetMap`, `CartoDB positron`, `Stamen Terrain`, …) require no key, while third-party tiles may.

## Error Handling & Edge Cases

- **Failure shape**: both tools catch all exceptions and return `{"status": "error", "message": "create_map failed: ..."}` / `"... create_web_map failed: ..."`.
- **Unsupported layer data**: `create_web_map` raises `ValueError(f"Unsupported data type for {data}")` for non-File/WKT/GeoDataFrame inputs; `create_map` ignores unknown types (geometry stays `None`) rather than failing.
- **Missing field in style**: `create_map` pops `label` defensively; `create_web_map` uses `style.get("label", "Layer")`.
- **Folium absence**: without the `maps` extra, `main.py` downgrades the import and logs a hint; calling the tool then returns an error message.
- **ScaleBar availability**: guarded import keeps `create_web_map` working on Folium without the plugin.

## Related Modules

Transform data before plotting with [`../ops/README.md`](../ops/README.md), fetch source layers with [`../data/README.md`](../data/README.md), and see [`../store/README.md`](../store/README.md) for how `output_dir` resolves to the storage root.

## Contributing

Add a rendering tool by placing a function in `maps/map_tool.py` or `maps/web_map_tool.py` and decorating it with `@gis_mcp.tool()`. Both modules are imported—and optionally downgraded—in `main.py`, so new tools register automatically. Manual verification: run `pytest tests/`, then render a small GeoDataFrame through each tool to confirm output files are written under the storage root.