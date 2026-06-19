"""Custom plugin example: project management tools for synthaid-quartus-mcp.

Place this file in your SYNTHAID_QUARTUS_MCP_PLUGIN_DIR directory.
Any .py file in that directory with @mcp.tool() decorators will be
automatically discovered and registered as MCP tools.
"""
from mcp.server.fastmcp import Context

# Import the mcp server instance and helpers from the main package
from synthaid_quartus_mcp.server import mcp, _require_session, _NO_SESSION, _safe_execute


@mcp.tool()
async def project_status(session_id: str = "default", ctx: Context = None) -> str:
    """Quick project health check: synthesis/fitter/assembler status + timing summary."""
    session = _require_session(ctx, session_id)
    if session is None:
        return _NO_SESSION.format(sid=session_id)

    tcl = """
set info ""
append info "TOP=[get_global_assignment -name TOP_LEVEL_ENTITY -quiet]\n"
append info "DEVICE=[get_global_assignment -name DEVICE -quiet]\n"
append info "MAP=[file exists *.map.rpt]\n"
append info "FIT=[file exists *.fit.rpt]\n"
append info "ASM=[file exists output_files/*.sof]\n"
puts $info
"""
    result = await _safe_execute(session, tcl, 10.0, "Status check failed")
    return f"=== Project Status ===\n{result}"


@mcp.tool()
async def list_assignments(name_filter: str = "", session_id: str = "default", ctx: Context = None) -> str:
    """List matching global assignments (e.g., VERILOG_FILE, DEVICE, etc.)."""
    session = _require_session(ctx, session_id)
    if session is None:
        return _NO_SESSION.format(sid=session_id)

    filter_clause = f'if {{[string match "*{name_filter}*" $name]}} {{puts "$name = $value"}}' if name_filter else 'puts "$name = $value"'
    tcl = f"""
set assignments [get_all_global_assignments -name *]
foreach {{name value}} $assignments {{
    {filter_clause}
}}
"""
    result = await _safe_execute(session, tcl, 15.0, "Assignment query failed")
    header = f"=== Assignments (filter: '{name_filter}') ===\n" if name_filter else "=== All Assignments ===\n"
    return header + (result if result.strip() else "No assignments found.")
