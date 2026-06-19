"""Entry module: sub-commands + MCP server startup.

Usage:
    python -m synthaid_quartus_mcp              # Start MCP server (stdio)
    python -m synthaid_quartus_mcp serve        # Same, explicit
    python -m synthaid_quartus_mcp version      # Show version
"""

from __future__ import annotations

import argparse
import sys

from synthaid_quartus_mcp import __version__


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="synthaid-quartus-mcp",
        description="SynthAid Quartus MCP Server -- AI-driven FPGA development assistant.",
    )
    sub = parser.add_subparsers(dest="cmd", metavar="COMMAND")

    sub.add_parser("serve", help="Start MCP server (stdio transport).")
    sub.add_parser("version", help="Show version and exit.")

    args = parser.parse_args()

    if args.cmd in (None, "serve"):
        from synthaid_quartus_mcp.server import mcp
        mcp.run(transport="stdio")
        return

    if args.cmd == "version":
        print(f"synthaid-quartus-mcp {__version__}")
        return


if __name__ == "__main__":
    main()
