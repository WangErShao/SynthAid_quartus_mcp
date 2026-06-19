"""FastMCP server instance, lifespan management, tool registration, Resources & Prompts.

Architecture:
  AI Tool (Claude/Cursor/Codex) --(stdio MCP)--> FastMCP Server
                                                     |
                                              SessionManager (lifespan context)
                                                     |
                                            QuartusSession (quartus_sh -s)
"""

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import FastMCP

from synthaid_quartus_mcp.config import find_quartus
from synthaid_quartus_mcp.quartus.session import QuartusSession
from synthaid_quartus_mcp.quartus.session_manager import SessionManager

_LOG_LEVEL = os.environ.get("LOG_LEVEL", "WARNING").upper()
if _LOG_LEVEL not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
    _LOG_LEVEL = "WARNING"
logging.basicConfig(
    level=_LOG_LEVEL,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

_manager_ref: SessionManager | None = None


@dataclass
class AppContext:
    session_manager: SessionManager


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    global _manager_ref
    try:
        quartus_path = find_quartus()
        logger.info("Detected Quartus: %s", quartus_path)
    except FileNotFoundError as e:
        logger.warning("Quartus path detection failed: %s", e)
        logger.warning("Tools still usable, but start_session requires explicit quartus_path.")
        quartus_path = ""

    manager = SessionManager(quartus_path=quartus_path)
    _manager_ref = manager
    try:
        yield AppContext(session_manager=manager)
    finally:
        _manager_ref = None
        await manager.close_all()


mcp = FastMCP(
    "synthaid-quartus-mcp",
    lifespan=app_lifespan,
)


# --------------------------------------------------------------------------- #
#  Helper functions
# --------------------------------------------------------------------------- #

def _get_manager(ctx) -> SessionManager:
    app_ctx: AppContext = ctx.request_context.lifespan_context
    return app_ctx.session_manager


_NO_SESSION = "[ERROR] Session '{sid}' does not exist. Call start_session first."


def _require_session(ctx, session_id: str) -> QuartusSession | None:
    return _get_manager(ctx).get(session_id)


async def _safe_execute(
    session: QuartusSession,
    tcl: str,
    timeout: float,
    error_label: str,
) -> str:
    """Safely execute Tcl, returning error string instead of throwing."""
    try:
        result = await session.execute(tcl, timeout=timeout)
        return result.summary
    except Exception as e:
        msg = f"[ERROR] {error_label}: {e}"
        if isinstance(e, (asyncio.TimeoutError, TimeoutError)):
            msg += (
                "\n\nTimeout != command failed. Quartus may still be executing. "
                "For long commands (compile/fit), use explicit timeout values. "
                "Long-running tasks: use run_synthesis/run_fitter/run_assembler "
                "(Python polls, non-blocking)."
            )
        return msg


# --------------------------------------------------------------------------- #
#  Resources
# --------------------------------------------------------------------------- #

@mcp.resource("synthaid-quartus://sessions")
async def resource_sessions() -> str:
    if _manager_ref is None:
        return json.dumps({"sessions": [], "message": "Server not initialized"})
    sessions = await _manager_ref.list_sessions()
    if not sessions:
        return json.dumps({"sessions": [], "message": "No active sessions"})
    return json.dumps({"sessions": sessions}, ensure_ascii=False)


@mcp.resource("synthaid-quartus://session/{session_id}/status")
def resource_session_status(session_id: str) -> str:
    if _manager_ref is None:
        return json.dumps({"error": "Server not initialized"})
    session = _manager_ref.get(session_id)
    if not session:
        return json.dumps({"error": f"Session '{session_id}' does not exist"})
    return json.dumps(session.status_dict(), ensure_ascii=False)


# --------------------------------------------------------------------------- #
#  Prompts
# --------------------------------------------------------------------------- #

@mcp.prompt()
def fpga_workflow() -> str:
    return (
        "Standard FPGA development workflow for Quartus:\n\n"
        "1. **Start session**: `start_session()` -- launches quartus_sh -s\n"
        "2. **Open project**: `run_tcl(\"project_open C:/path/to/project.qpf\")`\n"
        "3. **Create project** (if new): `run_tcl(\"project_new my_proj -overwrite\")`\n"
        "4. **Set device**: `safe_tcl(\"set_global_assignment -name DEVICE {0}\", args=['EP4CE22F17C6'])`\n"
        "5. **Add sources**: `safe_tcl(\"set_global_assignment -name VERILOG_FILE {0}\", args=['C:/src/top.v'])`\n"
        "6. **Set top**: `safe_tcl(\"set_global_assignment -name TOP_LEVEL_ENTITY {0}\", args=['my_top'])`\n"
        "7. **Synthesis**: `run_synthesis()`\n"
        "8. **Fitter**: `run_fitter()`\n"
        "9. **Timing check**: `get_timing_report` -- structured report with PASS/FAIL\n"
        "10. **Assembler**: `run_assembler()` -- generates .sof file\n"
        "11. **Program device**: `program_device()` (or just run_tcl quartus_pgm commands)\n\n"
        "Query info: `get_project_info`, progress: `get_flow_progress`\n"
        "For CRITICAL WARNING: `get_critical_warnings`\n"
        "For any Tcl not covered: `run_tcl(\"...\")` or `safe_tcl(...)`"
    )


@mcp.prompt()
def debug_timing() -> str:
    return (
        "Timing violation debug flow for Quartus:\n\n"
        "1. **First look**: `get_timing_report` -- structured summary with WNS/TNS\n"
        "2. **Clock analysis**: `run_tcl(\"report_clocks -panel_name {Clocks}\")`\n"
        "3. **CDC check**: `run_tcl(\"report_clock_transfers -panel_name {CDC}\")`\n"
        "4. **Timing details**: `run_tcl(\"report_timing -setup -npaths 50 -detail full_path\")`\n"
        "5. **FMax report**: `run_tcl(\"report_timing -to_clock [get_clocks] -panel_name {Fmax}\")`\n"
        "6. **Methodology**: `run_tcl(\"report_timing -panel_name {Methodology}\")`\n\n"
        "Common fixes:\n"
        "- Add pipeline registers to split long paths\n"
        "- Adjust clock frequency constraints in SDC\n"
        "- Use set_multicycle_path / set_false_path for non-critical paths\n"
        "- Enable retiming: `set_global_assignment -name PHYSICAL_SYNTHESIS_REGISTER_RETIMING ON`\n"
        "- Use Fast Input/Output registers: `set_global_assignment -name FAST_INPUT_REGISTER ON`"
    )


# --------------------------------------------------------------------------- #
#  Import tool modules to trigger @mcp.tool() decorators
# --------------------------------------------------------------------------- #

import importlib
import pkgutil
import sys

_TOOL_MODULES = [
    "diagnostic_tools", "flow_tools", "introspect_tools",
    "report_tools", "session_tools", "tcl_tools",
]

if getattr(sys, 'frozen', False):
    # PyInstaller frozen: pkgutil discards __path__ info
    for _mod in _TOOL_MODULES:
        importlib.import_module(f"synthaid_quartus_mcp.tools.{_mod}")
else:
    _tools_pkg = importlib.import_module("synthaid_quartus_mcp.tools")
    for _, _mod_name, _ in pkgutil.iter_modules(_tools_pkg.__path__):
        if not _mod_name.startswith("_"):
            importlib.import_module(f"synthaid_quartus_mcp.tools.{_mod_name}")

# ---- External plugin directory -----------------------------------------------
def _load_plugins_from_dir(plugin_dir):
    from pathlib import Path
    for _f in sorted(Path(plugin_dir).glob("*.py")):
        _spec = importlib.util.spec_from_file_location(_f.stem, _f)
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            _spec.loader.exec_module(_mod)
            logger.info("Loaded plugin: %s", _f.name)

# 1. Env var (highest priority)
_env_plugin_dir = os.environ.get("SYNTHAID_QUARTUS_MCP_PLUGIN_DIR")
if _env_plugin_dir and os.path.isdir(_env_plugin_dir):
    _load_plugins_from_dir(_env_plugin_dir)

# 2. Auto-scan: plugins/ next to exe or package
if getattr(sys, "frozen", False):
    _base = os.path.dirname(sys.executable)
else:
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_auto_plugin_dir = os.path.join(_base, "plugins")
if os.path.isdir(_auto_plugin_dir):
    _load_plugins_from_dir(_auto_plugin_dir)

