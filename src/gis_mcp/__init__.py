"""GIS MCP Server - A Model Context Protocol server for GIS operations."""

# Import subpackages so their @gis_mcp decorators register all tools,
# resources, and routes on the shared FastMCP instance.
from . import mcp, saver  # noqa: F401
from .ops import (  # noqa: F401
    geopandas_ops,
    pyproj_ops,
    pysal_ops,
    rasterio_ops,
    shapely_ops,
)
from .store import config, endpoints  # noqa: F401
from .data.pipeline import (  # noqa: F401
    climate_grid,
    imagery_bands,
    land_cover_map,
    network_graph,
    occurrence_points,
    vector_boundaries,
)

__all__ = [
    "mcp",
    "saver",
    "geopandas_ops",
    "pyproj_ops",
    "pysal_ops",
    "rasterio_ops",
    "shapely_ops",
    "config",
    "endpoints",
    "climate_grid",
    "imagery_bands",
    "land_cover_map",
    "network_graph",
    "occurrence_points",
    "vector_boundaries",
]