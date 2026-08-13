# FastMCP is the Python SDK for the MCP (Model Context Protocol) server.
# This module creates the single shared FastMCP instance used across the project:
#   - Other modules import it via `from .mcp import gis_mcp`;
#   - @gis_mcp.tool() registers a function as an LLM-callable tool;
#   - @gis_mcp.resource() registers a readable data resource;
#   - @gis_mcp.custom_route() registers a custom HTTP route;
#   - main.py starts the server via gis_mcp.run().
from fastmcp import FastMCP


gis_mcp = FastMCP("GIS MCP")