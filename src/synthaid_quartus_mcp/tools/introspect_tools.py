"""Project introspection tools."""
import logging
from mcp.server.fastmcp import Context
from synthaid_quartus_mcp.server import _require_session,_NO_SESSION,_safe_execute,mcp
logger=logging.getLogger(__name__)

@mcp.tool()
async def get_project_info(session_id:str="default",ctx:Context=None)->str:
    """Get project info: name, device, top-level, sources."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="puts \"TOP: [get_global_assignment -name TOP_LEVEL_ENTITY]\";puts \"DEVICE: [get_global_assignment -name DEVICE]\";puts \"FAMILY: [get_global_assignment -name FAMILY]\""
    return await _safe_execute(s,tcl,10.0,"")

@mcp.tool()
async def get_next_suggestion(session_id:str="default",ctx:Context=None)->str:
    """Suggest next step based on project state."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="set top [get_global_assignment -name TOP_LEVEL_ENTITY -quiet];set map_ok [file exists *.map.rpt];set fit_ok [file exists *.fit.rpt];set asm_ok [file exists output_files/*.sof];puts \"TOP=$top\";puts \"MAP=$map_ok\";puts \"FIT=$fit_ok\";puts \"ASM=$asm_ok\""
    r=await _safe_execute(s,tcl,5.0,"");o=r
    if "TOP=" not in o: return "No project open. Use: run_tcl('project_open <path>')"
    lines=dict(ln.split("=",1) for ln in o.splitlines() if "=" in ln)
    if not lines.get("TOP","").strip(): return "No top-level entity. Use: safe_tcl('set_global_assignment -name TOP_LEVEL_ENTITY {0}',args=['my_top'])"
    if lines.get("MAP","False").strip()=="False": return "Synthesis not run. Next: run_synthesis()"
    if lines.get("FIT","False").strip()=="False": return "Synthesis complete. Next: run_fitter()"
    if lines.get("ASM","False").strip()=="False": return "Fitter complete. Next: run_assembler(), then get_timing_report()"
    return "All complete. Next: get_timing_report(), then program_device()."

@mcp.tool()
async def get_pre_commit_summary(session_id:str="default",ctx:Context=None)->str:
    """Generate markdown summary for git commit body."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="set top [get_global_assignment -name TOP_LEVEL_ENTITY];set dev [get_global_assignment -name DEVICE];puts \"## Build Summary\";puts \"- **Top**: $top\";puts \"- **Device**: $dev\""
    return await _safe_execute(s,tcl,10.0,"")
