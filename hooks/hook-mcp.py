# Hook for mcp namespace package - forces PyInstaller to include all submodules.
# The namespace __init__.py (pkgutil.extend_path) prevents PyInstaller from
# discovering submodules. We bypass it by hardcoding the submodule list.
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

# ── All known mcp submodules (determined from the installed package) ──
hiddenimports = [
    "mcp",
    "mcp.__main__",
    "mcp.client",
    "mcp.client.session",
    "mcp.client.sse",
    "mcp.client.stdio",
    "mcp.client.streamable_http",
    "mcp.server",
    "mcp.server.fastmcp",
    "mcp.server.fastmcp.prompts",
    "mcp.server.fastmcp.resources",
    "mcp.server.fastmcp.tools",
    "mcp.server.fastmcp.utilities",
    "mcp.server.lowlevel",
    "mcp.server.lowlevel.helper_types",
    "mcp.server.lowlevel.server",
    "mcp.server.models",
    "mcp.server.session",
    "mcp.server.stdio",
    "mcp.server.sse",
    "mcp.server.streamable_http",
    "mcp.server.streamable_http_manager",
    "mcp.shared",
    "mcp.shared.context",
    "mcp.shared.exceptions",
    "mcp.shared.memory",
    "mcp.shared.message",
    "mcp.shared.session",
    "mcp.shared.version",
    "mcp.types",
]

datas = collect_data_files("mcp", include_py_files=True)
datas += copy_metadata("mcp")
