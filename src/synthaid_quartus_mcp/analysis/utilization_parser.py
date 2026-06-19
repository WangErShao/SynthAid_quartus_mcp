from __future__ import annotations
"""Resource utilization parser."""
from dataclasses import dataclass, field
import re

@dataclass
class ResourceEntry:
    name: str = ""
    used: int = 0
    available: int = 0
    percent: float = 0.0

@dataclass
class UtilizationReport:
    resources: list = field(default_factory=list)
    device: str = ""

    @property
    def critical_resources(self):
        return [r for r in self.resources if r.percent > 90.0]

    @property
    def warning_resources(self):
        return [r for r in self.resources if 70.0 < r.percent <= 90.0]

def parse_utilization(text: str) -> UtilizationReport:
    r = UtilizationReport()
    for line in text.splitlines():
        m = re.match(r"(\S[\w\s]+?)\s*:\s*([\d,]+)\s*/\s*([\d,]+)\s*[(<]?\s*([\d.]+)\s*%?", line)
        if not m:
            m = re.match(r"(\S[\w\s]+?)\s*:\s*([\d,]+)\s*/\s*([\d,]+)", line)
        if m:
            name = m.group(1).strip()
            used = int(m.group(2).replace(",", ""))
            available = int(m.group(3).replace(",", ""))
            r.resources.append(ResourceEntry(
                name=name, used=used, available=available,
                percent=used / available * 100.0 if available > 0 else 0.0,
            ))
    return r
