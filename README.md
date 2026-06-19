# synthaid-quartus-mcp

MCP (Model Context Protocol) Server for Intel Quartus Prime FPGA development.

Control Quartus Prime via AI tools (Claude Code / Cursor / Codex) using a lean, Tcl-native approach. Heavily inspired by [vivado-mcp](https://github.com/mapleleavessssssss-wq/vivado-mcp).

## Design Philosophy

Only 22 tools -- not 500. Quartus Tcl commands are powerful; AI can compose them itself via `run_tcl`. The tools we keep are those that add value beyond raw Tcl:

1. **Structured parsing**: Timing/IO/utilization reports -> JSON/structured output
2. **Diagnostic intelligence**: Warning classification with suggestions
3. **Cross-command protocol**: Sentinel framing, session management, timeouts, safety checks
4. **Offline analysis**: Parse QPF/QSF/SDC files without needing Quartus process

Everything else (creating projects, adding sources, running reports, configuring IP) -- just `run_tcl("...")`.

## Features

- **Subprocess session**: `quartus_sh -s` interactive Tcl shell, managed via asyncio subprocess
- **22 lean tools**: Session management, Tcl execution, flow stages, diagnostics, structured reports, project introspection, offline parsers
- **Safe Tcl**: Hex-encoded command wrapping prevents injection; `safe_tcl` with automatic quoting for paths containing spaces/special chars
- **Structured reports**: Timing (WNS/TNS, PASS/FAIL), IO pin assignments, resource utilization
- **Diagnostics**: Critical Warning / Error extraction and classification
- **Workflow guidance**: `get_next_suggestion` based on project state; `get_pre_commit_summary` for commit messages
- **Offline parsers**: Parse .qpf (project), .qsf (settings), .sdc (constraints) without Quartus
- **Cross-platform**: Windows and Linux supported


### Process Lifecycle

Each MCP client (Codex, CodeBuddy, Claude Code, etc.) spawns its own independent synthaid-quartus-mcp process on startup. Multiple clients = multiple processes, all running side-by-side without interference.

- Each process manages multiple Quartus sessions (start_session(session_id="...")) internally
- Process starts when the client connects, terminates when the client closes
- Check running processes: Get-Process *synthaid*

## How It Differs from vivado-mcp

| Feature | vivado-mcp | synthaid-quartus-mcp |
|---------|-----------|-------------|
| GUI mode | Yes (TCP server injection + attach) | No (Quartus lacks equivalent mechanism) |
| Session mode | GUI / Tcl / Attach | Tcl only (quartus_sh -s) |
| Tool count | 30 | 22 |
| Analysis parsers | Timing, IO, XDC, XCI, XPR, LTX, BIT, WCFG | Timing, SDC, QPF, QSF, Warnings, Utilization |
| Quirk hints | 6 dynamic hints auto-appended to error output | Planned for future |

## Requirements

- Python >= 3.10
- Intel Quartus Prime (Standard or Pro)
- `mcp` Python package

## Quick Start

### 1. Install

```bash
pip install -e .
```

### 2. Configure AI Tool

Add to your MCP client configuration (e.g., Claude Code's `~/.claude.json`):

```json
"quartus": {
  "command": "python",
  "args": ["-m", "synthaid_quartus_mcp"],
  "env": {
    "QUARTUS_PATH": "C:/intelFPGA/21.1/quartus/bin64/quartus_sh.exe"
  },
  "type": "stdio"
}
```

Or ensure `quartus_sh` is in system PATH and omit `QUARTUS_PATH`.

### 3. Restart your AI tool

That's it. You now have 22 Quartus tools available.

## Tools List

### Session Management
| Tool | Description |
|------|-------------|
| `start_session` | Start quartus_sh -s interactive shell |
| `stop_session` | Close specified session |
| `list_sessions` | List all active sessions |

### Tcl Execution (Core)
| Tool | Description |
|------|-------------|
| `run_tcl` | Execute arbitrary Quartus Tcl -- **primary tool for AI** |
| `safe_tcl` | Templated Tcl with auto-quoting of placeholders |

### Design Flow
| Tool | Description |
|------|-------------|
| `run_compilation` | Full compilation flow (synthesis + fitter + assembler) |
| `run_synthesis` | Analysis & Synthesis only |
| `run_fitter` | Fitter (Place & Route) only |
| `run_assembler` | Assembler (generate .sof) |
| `get_flow_progress` | Check compilation progress per stage |
| `program_device` | Program FPGA via quartus_pgm |

### Diagnostics
| Tool | Description |
|------|-------------|
| `get_critical_warnings` | Extract and classify CW/Errors from compilation |
| `check_bitstream_readiness` | READY/WARN/BLOCK pre-programming check |

### Structured Reports
| Tool | Description |
|------|-------------|
| `get_timing_report` | Timing summary with PASS/FAIL + WNS/TNS |
| `get_utilization_report` | Resource utilization (ALMs, DSP, BRAM, IOs) |
| `get_io_report` | Pin assignment report |

### Project Introspection
| Tool | Description |
|------|-------------|
| `get_project_info` | Project name, device, top-level, family |
| `get_next_suggestion` | Suggest next step based on project state |
| `get_pre_commit_summary` | Markdown summary for git commits |

### Offline Parsing (no Quartus needed)
| Tool | Description |
|------|-------------|
| `parse_qpf` | Parse .qpf project file |
| `parse_qsf` | Parse .qsf settings file |
| `parse_sdc` | Parse .sdc timing constraints |

## Architecture

```
AI Tool (Claude/Cursor/Codex) --(stdio MCP)--> FastMCP Server
                                                    |
                                             SessionManager (lifespan context)
                                                    |
                                           QuartusSession (quartus_sh -s)
                                                    |
                                          catch + UUID sentinel protocol
```

## Development

```bash
# Clone and install
git clone ...
cd synthaid_quartus_mcp
pip install -e ".[dev]"

# Run tests (no Quartus needed)
pytest

# Code check
ruff check src/ tests/
```

## License

[Apache License 2.0](LICENSE)
