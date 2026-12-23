"""RPA MCP Server — Windows UI automation for Claude Code & Desktop."""

import logging
import sys

# All logging to stderr (stdout = MCP JSON-RPC channel)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("rpa-tools")

# Register tool modules
from tools import windows
windows.register(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio")
