"""Structured report tools."""
import logging
from mcp.server.fastmcp import Context
from synthaid_quartus_mcp.server import _require_session,_NO_SESSION,_safe_execute,mcp
logger=logging.getLogger(__name__)

@mcp.tool()
async def get_timing_report(session_id:str="default",ctx:Context=None)->str:
    """Get timing analysis summary with pass/fail."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="set clks [get_clocks -quiet];if {[llength $clks]} {report_timing -to_clock $clks -setup -npaths 100 -panel_name {Timing Report}} else {report_timing -setup -npaths 100}"
    r=await _safe_execute(s,tcl,60.0,"Timing failed");o=r
    import re;wm=re.search(r"Worst-case slack[:\s]+(-?[\d.]+)",o)
    wns=float(wm.group(1)) if wm else None;fail=wns is not None and wns<0
    s2=f"=== Timing Summary === Status: {'FAIL' if fail else 'PASS'}\nSetup WNS = {wns} ns\n\n{o[:3000]}"
    if fail: s2+="\n\nTop violations detected. Consider CDC analysis or add multicycle/false_path constraints."
    return s2

@mcp.tool()
async def get_utilization_report(session_id:str="default",ctx:Context=None)->str:
    """Get structured resource utilization."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(s,"report_ram -panel_name {Resource Usage};report_io -panel_name {IO Usage}",30.0,"Utilization failed")

@mcp.tool()
async def get_io_report(session_id:str="default",ctx:Context=None)->str:
    """Get I/O pin assignment report."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(s,"report_io -panel_name {IO Report}",30.0,"IO report failed")
