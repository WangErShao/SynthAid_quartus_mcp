"""Tcl execution tools: run_tcl / safe_tcl."""
import logging
from mcp.server.fastmcp import Context
from synthaid_quartus_mcp.server import _require_session,_NO_SESSION,_safe_execute,mcp
logger=logging.getLogger(__name__)

@mcp.tool()
async def run_tcl(tcl_command:str,session_id:str="default",timeout:int=120,ctx:Context=None)->str:
    """Execute any Quartus Tcl command."""
    session=_require_session(ctx,session_id)
    if session is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(session,tcl_command,float(timeout),"Command execution failed")

@mcp.tool()
async def safe_tcl(template:str,args:str="",session_id:str="default",timeout:int=120,ctx:Context=None)->str:
    """Execute templated Tcl with auto-quoting of {0},{1},... placeholders."""
    session=_require_session(ctx,session_id)
    if session is None: return _NO_SESSION.format(sid=session_id)
    import json as _json
    args_list=_json.loads(args) if args else []
    from synthaid_quartus_mcp.quartus.tcl_utils import tcl_quote as _tcl_quote
    quoted=[_tcl_quote(a) for a in args_list]
    command=template.format(*quoted)
    return await _safe_execute(session,command,float(timeout),"Command execution failed")
