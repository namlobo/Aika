"""Standalone MCP server for scoped local file search (requires `mcp` package)."""
from __future__ import annotations

from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]


def create_server():
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("aika-files")

    @mcp.tool()
    def search_local_files(pattern: str = "*", subdir: str = "") -> list[str]:
        """Search filenames inside the Aika workspace directory (read-only)."""
        target = (WORKSPACE_ROOT / subdir).resolve()
        if not target.is_relative_to(WORKSPACE_ROOT):
            raise ValueError("Access outside workspace root is not permitted.")
        return [
            str(p.relative_to(WORKSPACE_ROOT))
            for p in target.rglob(pattern)
            if p.is_file() and ".venv" not in p.parts and "node_modules" not in p.parts
        ][:25]

    return mcp


if __name__ == "__main__":
    create_server().run()
