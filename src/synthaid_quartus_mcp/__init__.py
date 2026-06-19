"""SynthAid Quartus MCP Server -- AI-driven FPGA development assistant for Intel Quartus Prime."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("synthaid-quartus-mcp")
except PackageNotFoundError:
    __version__ = "unknown"
