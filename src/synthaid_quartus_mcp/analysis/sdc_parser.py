from __future__ import annotations
"""SDC constraint parser."""
from dataclasses import dataclass, field

@dataclass
class SdcConstraint:
    command: str = ""
    args: list = field(default_factory=list)
    raw: str = ""

def parse_sdc(filepath: str) -> list:
    constraints = []
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if not parts:
                continue
            cmd = parts[0]
            if cmd in ("create_clock","create_generated_clock","set_input_delay","set_output_delay",
                       "set_false_path","set_multicycle_path","set_clock_groups","set_clock_uncertainty",
                       "set_max_delay","set_min_delay"):
                constraints.append(SdcConstraint(command=cmd,args=parts[1:],raw=line))
    return constraints
