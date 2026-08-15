# gisMcp

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastMCP](https://img.shields.io/badge/FastMCP-2.13.1-orange)
![MCP](https://img.shields.io/badge/MCP-Server-6a8bff)
![Version](https://img.shields.io/badge/version-0.1.0-lightgrey)

## Overview

gisMcp is a refactored and self-hosted fork of an upstream open-source GIS MCP server. It exposes 98 geospatial tools through one FastMCP instance over stdio (default), HTTP, or SSE transports. An LLM agent can buffer geometries, reproject coordinates, clip rasters, run spatial statistics, download real-world datasets, and render the results as maps — all through plain JSON tool calls.

The codebase is organized into four packages, each documented in its own README:

- [`src/gis_mcp/ops`](src/gis_mcp/ops/README.md) — the analytical core: 86 tools wrapping Shapely, PyProj, GeoPandas, Rasterio, and PySAL.
- [`src/gis_mcp/data`](src/gis_mcp/data/README.md) — data acquisition: GADM boundaries, ERA5 climate grids, GBIF species occurrences, OSM street networks, ESA WorldCover, and Sentinel-2 imagery.
- [`src/gis_mcp/maps`](src/gis_mcp/maps/README.md) — visualization: static Matplotlib maps and interactive Folium web maps.
- [`src/gis_mcp/store`](src/gis_mcp/store/README.md) — persistence: a pluggable storage abstraction over local disk and Google Cloud Storage, plus storage HTTP endpoints.

## Quick Start

```bash
# 1) Install core + all extras (or pick specific groups)
uv pip install "gismcp[all]"

# 2) Run over stdio
gismcp

# 3) Run over HTTP/SSE
GIS_MCP_TRANSPORT=http gismcp        # MCP at /mcp, storage at /storage/...
GIS_MCP_TRANSPORT=sse gismcp         # MCP at /sse
```

Point an MCP client at `gismcp` (stdio) or `http://<host>:<port>/mcp` (HTTP/SSE) and the 98 tools become available to the model.

## Installation

The package is managed with `uv` and installed editable:

```bash
cd gisMcp
uv pip install -e .
```

Dependencies are declared in `pyproject.toml`. Optional groups map to feature areas:

| Extra | Provides |
| --- | --- |
| `vector-boundaries`, `climate-grid`, `occurrence-points`, `network-graph`, `land-cover-map`, `imagery-bands` | `data` downloaders |
| `maps` | Folium web maps |
| `gcp` | Google Cloud Storage backend |
| `test` | pytest tooling |
| `all` | everything above |

## Configuration

Storage is the main switchable concern. Set it via CLI flags or environment variables (documented in detail in the `store` README):

- `--storage-path /path` or `GIS_MCP_STORAGE_PATH` — local storage root (default `~/.gis_mcp/data`).
- `--storage-config '{"provider":"gcp",...}'` or `GIS_MCP_STORAGE_CONFIG` — structured config.
- `GIS_MCP_STORAGE_PROVIDER=gcp` plus `GIS_MCP_GCS_BUCKET`, `GIS_MCP_GCS_PREFIX`, `GIS_MCP_GCS_CREDENTIALS`, `GIS_MCP_GCS_PROJECT` — GCS via environment only.
- `--debug` — verbose logging.
- `GIS_MCP_TRANSPORT=stdio|http|sse`, `GIS_MCP_HOST`, `GIS_MCP_PORT` — transport selection.

## Examples

### Call tools through an MCP client

```python
import asyncio
from fastmcp import Client
from gis_mcp.mcp import gis_mcp

async def main():
    async with Client(gis_mcp) as client:
        r = await client.call_tool("buffer", {"geometry": "POINT(0 0)", "distance": 1.0})
        print(r.content[0].text)

asyncio.run(main())
```

### Everyday workflows

- **Vector analysis**: `download_boundaries` → `buffer` → `overlay_gpd` → `create_map`.
- **Raster processing**: `download_satellite_imagery` → `clip_raster_with_shapefile` → `compute_ndvi` → `create_map`.
- **Spatial statistics**: `weights_from_shapefile` → `morans_i` → `ols_with_spatial_diagnostics_safe`.
- **Web delivery**: `create_web_map` writes HTML under the storage root, served by `GET /storage/download?path=outputs/map.html`.

Agent framework examples live in [`examples/`](examples/) (LangGraph and Langchain).

## Testing

```bash
uv pip install "gismcp[test]"
pytest tests/        # 104 tests — storage, ops, save tool, helpers
```

The suite is transport-level: it drives the shared `gis_mcp` instance through a FastMCP test client, so it verifies the same code path a real LLM would hit.

## Repository Layout

```
gisMcp/
├── src/gis_mcp/
│   ├── mcp.py            # shared FastMCP instance
│   ├── main.py           # entry point (CLI, storage init, transports)
│   ├── ops/              # 86 analysis tools (5 modules)
│   ├── data/pipeline/    # 6 data downloaders
│   ├── maps/             # static + interactive map renderers
│   ├── store/            # storage abstraction + HTTP endpoints
│   └── saver.py          # universal result-saving tool
├── examples/             # LangGraph / Langchain agent templates
├── tests/                # pytest suite
└── pyproject.toml        # packaging, extras, entry point
```

## Related Modules

Each package README covers its API in depth: [`ops`](src/gis_mcp/ops/README.md) for transformations, [`data`](src/gis_mcp/data/README.md) for data acquisition, [`maps`](src/gis_mcp/maps/README.md) for visualization, and [`store`](src/gis_mcp/store/README.md) for persistence.

## Contributing

Refactoring and packaging notes for contributors: each package README has a Contributing section pointing at the project-wide conventions — extend a module in `ops/*_ops.py` or `data/pipeline/*`, register tools with `@gis_mcp.tool()`, keep heavy imports inside functions, and add tests in `tests/` before submitting changes.
