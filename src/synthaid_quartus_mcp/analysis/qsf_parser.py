from __future__ import annotations
"""QSF settings file parser."""
from dataclasses import dataclass, field

@dataclass
class QsfAssignment:
    name: str = ""
    value: str = ""
    target: str = ""

@dataclass
class QsfSettings:
    assignments: list = field(default_factory=list)
    source_files: list = field(default_factory=list)
    sdc_files: list = field(default_factory=list)

    def get_first(self, name: str):
        for a in self.assignments:
            if a.name == name:
                return a.value
        return None

def parse_qsf(filepath: str) -> QsfSettings:
    import shlex
    settings = QsfSettings()
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        if "set_global_assignment" in line:
            try:
                parts = shlex.split(line, posix=True)
            except ValueError:
                parts = line.split()
            name = ""
            value = ""
            for j, p in enumerate(parts):
                if p == "-name" and j + 1 < len(parts):
                    name = parts[j + 1]
            if i < len(lines) and "set_global_assignment" not in lines[i]:
                try:
                    vp = shlex.split(lines[i].strip(), posix=True)
                except ValueError:
                    vp = lines[i].strip().split()
                i += 1
                value = vp[-1] if vp else ""
            else:
                value = parts[-1] if parts else ""
            qchars = chr(34) + chr(39)
            value = value.strip(qchars)
            file_types = ("SOURCE_FILE", "VERILOG_FILE", "VHDL_FILE", "SYSTEMVERILOG_FILE", "BDF_FILE")
            if name in file_types:
                settings.source_files.append(value)
            elif name == "SDC_FILE":
                settings.sdc_files.append(value)
            else:
                settings.assignments.append(QsfAssignment(name=name, value=value))
    return settings
