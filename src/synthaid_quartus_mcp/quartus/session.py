"""QuartusSession: quartus_sh -s subprocess management and sentinel communication.

Launches ``quartus_sh -s`` interactive shell, communicates via catch + UUID sentinel
protocol over stdin/stdout. All I/O is serialized via asyncio.Lock.
"""

import asyncio
import collections
import logging
import time

from synthaid_quartus_mcp.quartus.base_session import BaseSession, SessionState
from synthaid_quartus_mcp.quartus.tcl_utils import (
    TclResult,
    clean_output,
    decode_quartus_output,
    generate_sentinel,
    make_sentinel_pattern,
    wrap_command,
)

logger = logging.getLogger(__name__)

_STDERR_RING_SIZE = 200


class QuartusSession(BaseSession):
    """Quartus interactive Tcl shell subprocess session (quartus_sh -s).

    Manages one quartus_sh -s process using catch + UUID sentinel protocol
    for reliable command execution and output collection.
    """

    def __init__(self, quartus_path: str, session_id: str = "default"):
        super().__init__(quartus_path=quartus_path, session_id=session_id)
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()
        self._stderr_buffer: collections.deque[str] = collections.deque(
            maxlen=_STDERR_RING_SIZE
        )
        self._stderr_task: asyncio.Task | None = None

    @property
    def mode(self) -> str:
        return "tcl"

    @property
    def is_alive(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def start(self, timeout: float = 60.0) -> str:
        if self.is_alive:
            return f"Session '{self.session_id}' is already running."

        self._state = SessionState.STARTING
        logger.info("Starting Quartus session '%s': %s", self.session_id, self.quartus_path)

        try:
            self._process = await asyncio.create_subprocess_exec(
                self.quartus_path,
                "-s",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except (OSError, FileNotFoundError) as e:
            self._state = SessionState.ERROR
            raise RuntimeError(f"Cannot start Quartus: {e}") from e

        banner = await self._read_startup_banner(timeout)
        self._state = SessionState.READY
        self._start_time = time.time()

        self._stderr_task = asyncio.create_task(self._drain_stderr())

        logger.info("Quartus session '%s' started", self.session_id)
        return banner

    async def _drain_stderr(self) -> None:
        assert self._process and self._process.stderr
        try:
            while True:
                raw = await self._process.stderr.readline()
                if not raw:
                    break
                line = decode_quartus_output(raw).rstrip("\r\n")
                if line:
                    self._stderr_buffer.append(line)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.debug("[%s] stderr drain exception: %s", self.session_id, e)

    def _recent_stderr(self, max_lines: int = 30) -> str:
        lines = list(self._stderr_buffer)[-max_lines:]
        return "\n".join(lines)

    async def _read_startup_banner(self, timeout: float) -> str:
        sentinel = generate_sentinel()
        pattern = make_sentinel_pattern(sentinel)

        probe = wrap_command('puts "QMCP_READY"', sentinel)
        assert self._process and self._process.stdin and self._process.stdout
        self._process.stdin.write(probe.encode("utf-8"))
        await self._process.stdin.drain()

        lines: list[str] = []
        try:
            deadline = asyncio.get_event_loop().time() + timeout
            while True:
                remaining = deadline - asyncio.get_event_loop().time()
                if remaining <= 0:
                    raise asyncio.TimeoutError()

                raw = await asyncio.wait_for(
                    self._process.stdout.readline(), timeout=remaining
                )
                if not raw:
                    raise RuntimeError("Quartus process exited unexpectedly.")

                line = decode_quartus_output(raw).rstrip("\r\n")
                m = pattern.search(line)
                if m:
                    break
                lines.append(line)

        except asyncio.TimeoutError:
            self._state = SessionState.ERROR
            raise RuntimeError(
                f"Quartus startup timeout ({timeout}s). "
                "Check quartus_sh path or increase timeout."
            )

        return clean_output("\n".join(lines))

    async def execute(self, tcl_command: str, timeout: float = 120.0) -> TclResult:
        if not self.is_alive:
            raise RuntimeError(
                f"Session '{self.session_id}' is not running. Call start_session first."
            )

        async with self._lock:
            self._state = SessionState.BUSY
            try:
                result = await self._execute_impl(tcl_command, timeout)
                self._state = SessionState.READY
                return result
            except Exception:
                if self.is_alive:
                    self._state = SessionState.READY
                else:
                    self._state = SessionState.ERROR
                raise

    async def _execute_impl(self, tcl_command: str, timeout: float) -> TclResult:
        assert self._process and self._process.stdin and self._process.stdout

        sentinel = generate_sentinel()
        pattern = make_sentinel_pattern(sentinel)
        wrapped = wrap_command(tcl_command, sentinel)

        logger.debug("[%s] Sending: %s", self.session_id, tcl_command[:200])
        self._process.stdin.write(wrapped.encode("utf-8"))
        await self._process.stdin.drain()

        output_lines: list[str] = []
        return_code = -1

        try:
            deadline = asyncio.get_event_loop().time() + timeout
            while True:
                remaining = deadline - asyncio.get_event_loop().time()
                if remaining <= 0:
                    raise asyncio.TimeoutError()

                raw = await asyncio.wait_for(
                    self._process.stdout.readline(), timeout=remaining
                )
                if not raw:
                    raise RuntimeError(
                        f"Quartus process terminated unexpectedly (session '{self.session_id}')."
                    )

                line = decode_quartus_output(raw).rstrip("\r\n")

                m = pattern.search(line)
                if m:
                    return_code = int(m.group(1))
                    break

                if not line.startswith("QMCP_ERR:"):
                    output_lines.append(line)
                else:
                    output_lines.append(line[len("QMCP_ERR: "):])

        except asyncio.TimeoutError:
            raise asyncio.TimeoutError(
                f"Command execution timeout ({timeout}s).\n"
                f"Session: {self.session_id}\n"
                f"Command: {tcl_command[:200]}"
            )

        output = clean_output("\n".join(output_lines))
        is_error = return_code != 0

        if is_error:
            stderr_tail = self._recent_stderr(max_lines=30)
            if stderr_tail and stderr_tail not in output:
                output = (
                    f"{output}\n--- stderr (last 30 lines) ---\n{stderr_tail}"
                    if output
                    else f"--- stderr (last 30 lines) ---\n{stderr_tail}"
                )

        logger.debug("[%s] Result: rc=%d, output=%d chars", self.session_id, return_code, len(output))

        return TclResult(output=output, return_code=return_code, is_error=is_error)

    async def stop(self, timeout: float = 10.0) -> None:
        if not self._process:
            return

        logger.info("Closing Quartus session '%s'...", self.session_id)

        if self._stderr_task and not self._stderr_task.done():
            self._stderr_task.cancel()
            try:
                await self._stderr_task
            except (asyncio.CancelledError, Exception):
                pass
            self._stderr_task = None

        if self.is_alive and self._process.stdin:
            try:
                self._process.stdin.write(b"exit\n")
                await self._process.stdin.drain()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

        if self.is_alive:
            try:
                await asyncio.wait_for(self._process.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                logger.warning(
                    "Quartus session '%s' did not exit in %ss, force kill.",
                    self.session_id, timeout,
                )
                self._process.kill()
                await self._process.wait()

        self._state = SessionState.STOPPED
        self._process = None
        logger.info("Quartus session '%s' closed.", self.session_id)
