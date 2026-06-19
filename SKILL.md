# synthaid-quartus-mcp-build

Build synthaid-quartus-mcp into a standalone Windows .exe with plugin support.

## When to use
When the user asks to build, package, or release synthaid-quartus-mcp as an .exe file for distribution.

## Prerequisites

### Python environment
- Use the Python that has `mcp` package installed (NOT any Python).
- On WangQiang''s machine: `C:\Users\WangQiang\AppData\Local\Programs\Python\Python312\python.exe`

Check which Python to use:
```
& "C:\Users\WangQiang\AppData\Local\Programs\Python\Python312\python.exe" -c "import mcp; print(mcp.__file__)"
```
If this prints a path, that''s the right Python.

### Required packages
Install in the CORRECT Python:
```
& "C:\Users\WangQiang\AppData\Local\Programs\Python\Python312\python.exe" -m pip install pyinstaller
```

The `mcp` package must already be installed in this Python. If not, install it first.

### Project files required
- `src/synthaid_quartus_mcp/` — all source code
- `hooks/hook-mcp.py` — PyInstaller hook for mcp namespace package

## Build command

Set `$py` to the correct Python, then run:
```
$py = "C:\Users\WangQiang\AppData\Local\Programs\Python\Python312\python.exe"
$version = "0.1.0"
$date = (Get-Date -Format "yyyyMMdd")
$name = "synthaid-quartus-mcp-v$version-$date"

Remove-Item "build" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "dist" -Recurse -Force -ErrorAction SilentlyContinue

& $py -m PyInstaller `
    --onefile `
    --name $name `
    --clean `
    --additional-hooks-dir hooks `
    --collect-all starlette `
    --collect-all uvicorn `
    --collect-all pydantic `
    --collect-all pydantic_core `
    --collect-all pydantic_settings `
    --collect-all anyio `
    --collect-all httpx `
    --hidden-import synthaid_quartus_mcp.tools.diagnostic_tools `
    --hidden-import synthaid_quartus_mcp.tools.flow_tools `
    --hidden-import synthaid_quartus_mcp.tools.introspect_tools `
    --hidden-import synthaid_quartus_mcp.tools.report_tools `
    --hidden-import synthaid_quartus_mcp.tools.session_tools `
    --hidden-import synthaid_quartus_mcp.tools.tcl_tools `
    --add-data "src/synthaid_quartus_mcp/tools;synthaid_quartus_mcp/tools" `
    --add-data "src/synthaid_quartus_mcp/analysis;synthaid_quartus_mcp/analysis" `
    --add-data "src/synthaid_quartus_mcp/quartus;synthaid_quartus_mcp/quartus" `
    src/synthaid_quartus_mcp/__main__.py
```

Output: `dist/synthaid-quartus-mcp-v0.1.0-YYYYMMDD.exe` (~20 MB)

## EXE naming convention
`synthaid-quartus-mcp-v{pyproject.toml version}-{YYYYMMDD}.exe`

Example: `synthaid-quartus-mcp-v0.1.0-20260619.exe`

## Why --collect-all is needed

`mcp` is a namespace package (`pkgutil.extend_path` in `__init__.py`). PyInstaller cannot discover its submodules automatically. The `hooks/hook-mcp.py` file hardcodes all known mcp submodule names. Additionally, mcp''s dependencies (starlette, uvicorn, pydantic, etc.) must be collected explicitly because PyInstaller cannot trace imports through namespace packages.

## The hook-mcp.py file

Located at `hooks/hook-mcp.py` in the project root. If mcp adds new submodules in a future version, the `hiddenimports` list must be updated.

## After build — clean up

```
Remove-Item "build" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "*.spec" -Force -ErrorAction SilentlyContinue
```

Keep only `dist/synthaid-quartus-mcp-v*.exe`.

## User-side: how to add custom plugins

Users who receive the .exe can extend it without any code changes:

### Option A: auto-scan (zero config)
Create a `plugins/` directory next to the .exe:
```
C:\quartus\
  synthaid-quartus-mcp-v0.1.0-20260619.exe
  plugins/
    my_tool.py
```

Any `.py` file in `plugins/` with `@mcp.tool()` decorators is auto-discovered at startup.

### Option B: env var (explicit path)
Set `SYNTHAID_QUARTUS_MCP_PLUGIN_DIR` in MCP config to point to any directory:
```json
"env": {
    "SYNTHAID_QUARTUS_MCP_PLUGIN_DIR": "C:/my_custom_plugins"
}
```

### Plugin file format
```python
from synthaid_quartus_mcp.server import mcp

@mcp.tool()
async def my_custom_tool() -> str:
    return "Hello from plugin!"
```

The `@mcp.tool()` decorator is all that''s needed — the auto-scan handles registration.

## Common issues

| Problem | Cause | Fix |
|---------|-------|-----|
| `ModuleNotFoundError: No module named ''mcp''` at exe runtime | Used the wrong Python for PyInstaller | Use the Python that has `mcp` installed |
| `collect_submodules(''mcp'')` returns 0 | mcp namespace package prevents discovery | The hook file handles this; do NOT rely on `collect_submodules` |
| Plugin not loaded | `plugins/` not next to .exe, or .py file has syntax error | Check path and run with `LOG_LEVEL=INFO` to see load messages |
| Exe much larger than expected | `--collect-all` for many packages | Expected ~20 MB; starlette/uvicorn/pydantic are large dependencies |
