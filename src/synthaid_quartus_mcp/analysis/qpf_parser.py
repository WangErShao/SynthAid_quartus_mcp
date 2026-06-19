from __future__ import annotations
"""QPF project file parser."""
from dataclasses import dataclass, field

@dataclass
class QpfProject:
    project_name: str = ""
    project_version: str = ""
    top_level_entity: str = ""
    family: str = ""
    device: str = ""
    raw_assignments: list = field(default_factory=list)

def parse_qpf(filepath: str) -> QpfProject:
    proj = QpfProject()
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                key = key.strip()
                qchars = chr(34) + chr(39)
                value = value.strip().strip(qchars)
                if key == "PROJECT_REVISION":
                    proj.project_name = value
                elif key == "PROJECT_VERSION":
                    proj.project_version = value
                else:
                    proj.raw_assignments.append((key, value))
    return proj
