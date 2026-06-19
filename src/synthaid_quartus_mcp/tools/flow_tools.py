"""Design flow tools."""
import logging,subprocess
from mcp.server.fastmcp import Context
from synthaid_quartus_mcp.server import _require_session,_NO_SESSION,_safe_execute,mcp
logger=logging.getLogger(__name__)

@mcp.tool()
async def run_compilation(session_id:str="default",timeout:int=3600,ctx:Context=None)->str:
    """Run full compilation flow."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(s,"execute_flow -compile",float(timeout),"Compilation failed")

@mcp.tool()
async def run_synthesis(session_id:str="default",timeout:int=1800,ctx:Context=None)->str:
    """Run Analysis & Synthesis only."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(s,"execute_module -tool map",float(timeout),"Synthesis failed")

@mcp.tool()
async def run_fitter(session_id:str="default",timeout:int=3600,ctx:Context=None)->str:
    """Run Fitter only."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(s,"execute_module -tool fit",float(timeout),"Fitter failed")

@mcp.tool()
async def run_assembler(session_id:str="default",timeout:int=600,ctx:Context=None)->str:
    """Run Assembler only."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    return await _safe_execute(s,"execute_module -tool asm",float(timeout),"Assembler failed")

@mcp.tool()
async def get_flow_progress(session_id:str="default",ctx:Context=None)->str:
    """Check compilation progress."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    tcl="set modules [list map fit asm tan];foreach m $modules {set rpt [glob -nocomplain *.$m.rpt];if {[llength $rpt]} {puts \"$m: done\"} else {puts \"$m: not run\"}}"
    return await _safe_execute(s,tcl,10.0,"Progress check failed")

@mcp.tool()
async def program_device(sof_path:str="",cable:str="1",session_id:str="default",ctx:Context=None)->str:
    """Program FPGA via quartus_pgm."""
    s=_require_session(ctx,session_id)
    if s is None: return _NO_SESSION.format(sid=session_id)
    if not sof_path:
        r=await _safe_execute(s,"set f [glob -nocomplain output_files/*.sof];if {[llength $f]} {puts [lindex $f 0]} else {puts NONE}",5.0,"")
        sof_path=r.strip()
        if sof_path=="NONE" or not sof_path: return "[ERROR] No .sof found. Run assembler first."
    try:
        p=subprocess.run(["quartus_pgm","-c",cable,"-m","JTAG","-o",f"p;{sof_path}"],capture_output=True,text=True,timeout=60)
        if p.returncode==0: return f"[OK] Programmed: {sof_path}\n{p.stdout}"
        return f"[ERROR] Programming failed (rc={p.returncode})\n{p.stderr}"
    except FileNotFoundError: return "[ERROR] quartus_pgm not found."
    except subprocess.TimeoutExpired: return "[ERROR] Programming timed out."
