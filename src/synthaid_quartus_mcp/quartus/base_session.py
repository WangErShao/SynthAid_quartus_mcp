"""Session abstraction base class.

Single implementation for subprocess mode:
- ``QuartusSession`` -- Start ``quartus_sh -s`` headless process

Tools layer operates through BaseSession interface, unaware of concrete implementation.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from enum import Enum


class SessionState(str, Enum):
    STARTING = "starting"
    READY = "ready"
    BUSY = "busy"
    STOPPED = "stopped"
    ERROR = "error"
    DEAD = "dead"


class BaseSession(ABC):
    """Quartus session abstraction base class."""

    def __init__(self, quartus_path: str, session_id: str = "default"):
        self.quartus_path = quartus_path
        self.session_id = session_id
        self._state: SessionState = SessionState.STOPPED
        self._start_time: float | None = None

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def uptime_seconds(self) -> float:
        if self._start_time is None:
            return 0.0
        return time.time() - self._start_time

    @property
    @abstractmethod
    def is_alive(self) -> bool:
        """Whether session can still respond to commands."""

    @property
    @abstractmethod
    def mode(self) -> str:
        """Session type: ``"tcl"``."""

    @abstractmethod
    async def start(self, timeout: float = 60.0) -> str:
        """Start or connect Quartus, return startup message."""

    @abstractmethod
    async def execute(self, tcl_command: str, timeout: float = 120.0):
        """Execute a Tcl command and return result."""

    @abstractmethod
    async def stop(self, timeout: float = 10.0) -> None:
        """Close session."""

    def status_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "mode": self.mode,
            "state": self._state.value,
            "quartus_path": self.quartus_path,
            "is_alive": self.is_alive,
            "uptime_seconds": round(self.uptime_seconds, 1),
        }
