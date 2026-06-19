"""Tcl command wrapping, output cleaning, path conversion, safe quoting utilities.

Core responsibilities:
- Generate catch + sentinel wrapped commands (hex encoding to prevent injection)
- Clean Quartus output (remove prompts, ANSI sequences)
- Windows path to Tcl forward-slash path conversion
- Tcl string safe quoting and identifier whitelist validation
"""

import re
import sys
import uuid
from dataclasses import dataclass

# --------------------------------------------------------------------------- #
#  Constants & Regex
# --------------------------------------------------------------------------- #

# Quartus Tcl prompt patterns (quartus_sh -s gives "tcl>")
_QUARTUS_PROMPT_RE = re.compile(r"^tcl>\s*", re.MULTILINE)
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")
_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_.:\-]+$")

MAX_OUTPUT_CHARS = 50_000


# --------------------------------------------------------------------------- #
#  TclResult data class
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class TclResult:
    """Tcl command execution result."""
    output: str
    return_code: int   # 0=OK, 1=ERROR
    is_error: bool

    @property
    def summary(self) -> str:
        text = self.output
        if len(text) > MAX_OUTPUT_CHARS:
            text = (
                text[:MAX_OUTPUT_CHARS]
                + f"\n\n... [output truncated, {len(self.output)} chars total, "
                f"showing first {MAX_OUTPUT_CHARS}]"
            )
        if self.is_error:
            return f"[ERROR] (rc={self.return_code})\n{text}"
        return text if text.strip() else "[OK] Command executed successfully (no output)."


# --------------------------------------------------------------------------- #
#  Safe quoting & validation
# --------------------------------------------------------------------------- #

def validate_identifier(value: str, param_name: str) -> str:
    """Whitelist-validate Quartus identifier (run_name / part / revision etc.).

    Rejects any character that could construct Tcl injection (spaces, semicolons, brackets).
    """
    if not value or not _SAFE_ID_RE.match(value):
        raise ValueError(
            f"Parameter '{param_name}' contains illegal characters: {value!r}. "
            f"Only letters, digits, underscores, dots, colons, hyphens allowed."
        )
    return value


def tcl_quote(value: str) -> str:
    """Safely quote a Tcl string value, escaping special characters.

    Escape rules:
    - ``\\`` -> ``\\\\``
    - ``"``  -> ``\\"``
    - ``$``  -> ``\\$``
    - ``[``  -> ``\\[``, ``]`` -> ``\\]``
    - ``{``  -> ``\\{``, ``}`` -> ``\\}``

    Returns double-quoted Tcl string, e.g. ``"C:/path/to/\\$dir"``.
    """
    value = value.replace("\\", "\\\\")
    value = value.replace('"', '\\"')
    value = value.replace("$", "\\$")
    value = value.replace("[", "\\[")
    value = value.replace("]", "\\]")
    value = value.replace("{", "\\{")
    value = value.replace("}", "\\}")
    return f'"{value}"'


# --------------------------------------------------------------------------- #
#  Sentinel protocol
# --------------------------------------------------------------------------- #

def generate_sentinel() -> str:
    return f"QMCP_{uuid.uuid4().hex[:12]}"


def wrap_command(tcl_command: str, sentinel: str) -> str:
    """Wrap user Tcl command in catch + sentinel block.

    Command is hex-encoded to prevent injection, then decoded on Tcl side
    via ``binary format H*`` and executed via ``uplevel #0``.

    Compatible with Tcl 8.5+ (no ``binary decode base64`` dependency).
    """
    hex_encoded = tcl_command.encode("utf-8").hex()
    return (
        f'set __cmd [encoding convertfrom utf-8 '
        f'[binary format H* {hex_encoded}]]\n'
        f'set __rc [catch {{uplevel #0 $__cmd}} __out __opts]\n'
        f'if {{$__rc == 0}} {{ puts $__out }}\n'
        f'if {{$__rc != 0}} {{ puts "QMCP_ERR: $__out" }}\n'
        f'puts "<<<{sentinel}_RC=$__rc>>>"\n'
        f'flush stdout\n'
    )


def make_sentinel_pattern(sentinel: str) -> re.Pattern:
    return re.compile(rf"<<<{re.escape(sentinel)}_RC=(\d+)>>>")


# --------------------------------------------------------------------------- #
#  Output cleaning
# --------------------------------------------------------------------------- #

def clean_output(raw: str) -> str:
    """Clean Quartus raw output.

    Removes:
    - ANSI escape sequences
    - Quartus Tcl prompt (tcl>)
    - Multiple blank lines (collapse 3+ to 2)
    - Leading/trailing whitespace
    """
    text = _ANSI_ESCAPE_RE.sub("", raw)
    text = _QUARTUS_PROMPT_RE.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def decode_quartus_output(raw: bytes) -> str:
    """Decode Quartus subprocess stdout/stderr bytes.

    Double-layer fallback for Windows Chinese systems:
    1. UTF-8 strict decode; if success and no U+FFFD, return
    2. UTF-8 fails or contains U+FFFD -> fallback to system ANSI (CP936 on Chinese Win)
    """
    try:
        text = raw.decode("utf-8")
        if "\ufffd" not in text:
            return text
    except UnicodeDecodeError:
        pass
    if sys.platform == "win32":
        try:
            return raw.decode("mbcs")
        except (UnicodeDecodeError, LookupError):
            pass
    return raw.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- #
#  Path conversion
# --------------------------------------------------------------------------- #

def to_tcl_path(windows_path: str) -> str:
    """Convert filesystem path to safe Tcl string.

    1. Backslash -> forward slash
    2. Use tcl_quote() to escape $ [ ] { } etc. and wrap in double quotes
    """
    normalized = windows_path.replace("\\", "/")
    return tcl_quote(normalized)
