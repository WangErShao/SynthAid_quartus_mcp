"""SessionManager: Multiple Quartus instance management.

Each session_id maps to one independent session instance.
Single mode supported: ``mode="tcl"`` (quartus_sh -s subprocess).
"""

import asyncio
import logging
import re

from synthaid_quartus_mcp.quartus.base_session import BaseSession
from synthaid_quartus_mcp.quartus.session import QuartusSession

logger = logging.getLogger(__name__)

_SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9_\-]{1,64}$")


def _validate_session_id(session_id: str) -> str:
    if not _SESSION_ID_RE.match(session_id):
        raise ValueError(
            f"Invalid session_id: {session_id!r}. "
            f"Only letters, digits, underscores, hyphens allowed, length 1-64."
        )
    return session_id


class SessionManager:
    """Manage multiple Quartus session instances."""

    def __init__(self, quartus_path: str):
        self._default_quartus_path = quartus_path
        self._sessions: dict[str, BaseSession] = {}

    @property
    def default_quartus_path(self) -> str:
        return self._default_quartus_path

    def get(self, session_id: str) -> BaseSession | None:
        _validate_session_id(session_id)
        session = self._sessions.get(session_id)
        if session and not session.is_alive:
            logger.warning("Session '%s' is dead, auto-cleaning.", session_id)
            del self._sessions[session_id]
            return None
        return session

    async def start_session(
        self,
        session_id: str = "default",
        quartus_path: str | None = None,
        timeout: float = 60.0,
        mode: str = "tcl",
    ) -> tuple[BaseSession, str]:
        _validate_session_id(session_id)

        existing = self.get(session_id)
        if existing:
            return existing, f"Session '{session_id}' already running (mode={existing.mode})."

        path = quartus_path or self._default_quartus_path
        session = QuartusSession(quartus_path=path, session_id=session_id)

        try:
            banner = await session.start(timeout=timeout)
        except Exception as e:
            logger.warning("Session '%s' start failed (%s: %s), cleanup.", session_id, type(e).__name__, e)
            try:
                await session.stop()
            except Exception as cleanup_err:
                logger.warning("Cleanup after failed start also failed: %s", cleanup_err)
            raise

        self._sessions[session_id] = session
        return session, banner

    async def get_or_start(
        self,
        session_id: str = "default",
        quartus_path: str | None = None,
    ) -> BaseSession:
        session = self.get(session_id)
        if session:
            return session
        session, _ = await self.start_session(session_id=session_id, quartus_path=quartus_path)
        return session

    async def stop_session(self, session_id: str) -> str:
        session = self._sessions.get(session_id)
        if not session:
            return f"Session '{session_id}' does not exist."
        await session.stop()
        self._sessions.pop(session_id, None)
        return f"Session '{session_id}' closed."

    async def close_all(self) -> None:
        session_ids = list(self._sessions.keys())
        for sid in session_ids:
            session = self._sessions.pop(sid, None)
            if session:
                try:
                    await session.stop()
                except Exception as e:
                    logger.error("Closing session '%s' failed: %s", sid, e)
        logger.info("All Quartus sessions cleaned up.")

    async def list_sessions(self) -> list[dict]:
        return [s.status_dict() for s in self._sessions.values()]

    def prune_dead(self) -> list[str]:
        dead = [sid for sid, s in self._sessions.items() if not s.is_alive]
        for sid in dead:
            del self._sessions[sid]
        return dead
