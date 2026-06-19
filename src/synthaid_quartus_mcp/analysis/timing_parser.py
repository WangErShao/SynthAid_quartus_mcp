# -*- coding: utf-8 -*-
from __future__ import annotations
"""Timing report parser."""
from dataclasses import dataclass, field
import re

@dataclass
class TimingPath:
    source: str = ""
    destination: str = ""
    slack: float = 0.0
    data_arrival: float = 0.0
    clock_arrival: float = 0.0
    levels: int = 0
    data_path: list = field(default_factory=list)

@dataclass
class TimingReport:
    clock: str = ""
    wns: float | None = None
    tns: float | None = None
    failing_endpoints: int = 0
    total_endpoints: int = 0
    paths: list = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.wns is not None and self.wns >= 0.0

def parse_timing_report(text: str) -> TimingReport:
    r = TimingReport()
    wm = re.search(r"Worst-case slack[:\s]+(-?[\d.]+)", text)
    if wm:
        r.wns = float(wm.group(1))
    tm = re.search(r"Total Negative Slack[:\s]+(-?[\d.]+)", text)
    if tm:
        r.tns = float(tm.group(1))
    fm = re.search(r"(\d+)\s+failing\s+endpoints", text, re.IGNORECASE)
    if fm:
        r.failing_endpoints = int(fm.group(1))
    tt = re.search(r"of\s+(\d+)\s+total", text, re.IGNORECASE)
    if tt:
        r.total_endpoints = int(tt.group(1))
    cm = re.search(r"Clock[:\s]+(\S+)", text)
    if cm:
        r.clock = cm.group(1)
    return r
