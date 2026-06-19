"""Session management tools: start_session / stop_session / list_sessions."""

import json, logging
from mcp.server.fastmcp import Context
from synthaid_quartus_mcp.server import _get_manager, mcp

logger = logging.getLogger(__name__)

@mcp.tool()
async def start_session(session_id:str="default",quartus_path:str="",timeout:int=60,ctx:Context=None)->str:
    """Start a new Quartus session using quartus_sh -s interactive shell."""
    manager=_get_manager(ctx)
    path=quartus_path if quartus_path else None
    try:
        session,banner=await manager.start_session(session_id=session_id,quartus_path=path,timeout=float(timeout))
        status=session.status_dict()
        return f"Session '{session_id}' ready (mode={status['mode']}).\nQuartus: {status['quartus_path']}\nState: {status['state']}\n\n--- Startup Info ---\n{banner}"
    except ValueError as e: return f"[ERROR] {e}"
    except Exception as e: return f"[ERROR] Failed to start session '{session_id}': {e}"

@mcp.tool()
async def stop_session(session_id:str="default",ctx:Context=None)->str:
    """Close the specified Quartus session."""
    manager=_get_manager(ctx)
    try: return await manager.stop_session(session_id)
    except Exception as e:
        logger.error("Closing session '%s' failed: %s",session_id,e)
        return f"[ERROR] Failed to close session '{session_id}': {type(e).__name__}: {e}. Session retained, retry stop_session."

@mcp.tool()
async def list_sessions(ctx:Context=None)->str:
    """List all active Quartus sessions and their status."""
    manager=_get_manager(ctx)
    sessions=await manager.list_sessions()
    if not sessions: return "No active Quartus sessions. Use start_session to start one."
    return json.dumps(sessions,indent=2,ensure_ascii=False)
