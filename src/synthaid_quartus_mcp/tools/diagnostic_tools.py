"""Diagnostic tools."""
import logging
from mcp.server.fastmcp import Context
from synthaid_quartus_mcp.server import _require_session,_NO_SESSION,_safe_execute,mcp
logger=logging.getLogger(__name__)

@mcp.tool()
async def get_critical_warnings(session_id:str="default",compare_with_last:bool=False,ctx:Context=None)->str:
    """Extract and classify Critical Warnings and Errors from compilation."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="load_package report;if {[catch {load_report} _]} {return};set panels [get_report_panel_names];foreach p $panels {set rows [get_report_panel_data -row 99999 $p];puts \"PANEL: $p\";foreach r $rows {puts $r}}"
    r=await _safe_execute(s,tcl,30.0,"");o=r
    errors=[];criticals=[]
    for ln in o.splitlines():
        if "Critical Warning" in ln: criticals.append(ln.strip())
        elif "Error (" in ln: errors.append(ln.strip())
    if not errors and not criticals: return f"=== Diagnostics ===\nerrors=0, critical_warnings=0\n\nNo issues found.\n{o[:1500]}"
    parts=[f"=== Diagnostics ===\nerrors={len(errors)}, critical_warnings={len(criticals)}"]
    if criticals: parts.append(f"\n--- Critical Warnings ({len(criticals)}) ---");parts.extend(criticals[:20])
    if errors: parts.append(f"\n--- Errors ({len(errors)}) ---");parts.extend(errors[:20])
    return "\n".join(parts)

@mcp.tool()
async def check_bitstream_readiness(session_id:str="default",ctx:Context=None)->str:
    """Pre-programming safety check: READY/WARN/BLOCK."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="set status BLOCK;if {[file exists output_files/*.sof]} {set status READY} elseif {[file exists *.fit.rpt]} {set status WARN};puts \"STATUS: $status\""
    return await _safe_execute(s,tcl,10.0,"")
