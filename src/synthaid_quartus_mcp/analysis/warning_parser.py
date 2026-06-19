from __future__ import annotations
"""Warning/Error parser."""
from dataclasses import dataclass, field
import re

@dataclass
class WarningEntry:
    level: str = ""
    message_id: str = ""
    message: str = ""
    count: int = 1

@dataclass
class WarningReport:
    errors: list = field(default_factory=list)
    critical_warnings: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0

def parse_warnings(text: str) -> WarningReport:
    r = WarningReport()
    for line in text.splitlines():
        m = re.match(r"(Critical Warning|Warning|Error)\s*[(\[](\d+)[)\]]:?\s*(.+)", line.strip(), re.IGNORECASE)
        if not m:
            continue
        level, msg_id, message = m.group(1).strip(), m.group(2), m.group(3).strip()
        entry = WarningEntry(level=level, message_id=msg_id, message=message)
        if "Error" in level:
            r.errors.append(entry)
        elif "Critical Warning" in level:
            r.critical_warnings.append(entry)
        else:
            r.warnings.append(entry)
    return r
