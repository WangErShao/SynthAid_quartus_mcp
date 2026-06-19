from __future__ import annotations
"""Quartus path detection and global configuration.

Detection priority:
1. QUARTUS_PATH environment variable
2. System PATH (quartus_sh or quartus_sh.exe)
3. Platform-specific default install paths (latest version)
"""

import glob
import os
import shutil
import sys
from pathlib import Path


def _default_install_globs() -> list[str]:
    if sys.platform == "win32":
        return [
            "C:/intelFPGA/*/quartus/bin64/quartus_sh.exe",
            "C:/intelFPGA_lite/*/quartus/bin64/quartus_sh.exe",
            "C:/altera/*/quartus/bin64/quartus_sh.exe",
            "D:/intelFPGA/*/quartus/bin64/quartus_sh.exe",
            "D:/intelFPGA_lite/*/quartus/bin64/quartus_sh.exe",
        ]
    else:
        return [
            "/opt/intelFPGA/*/quartus/bin/quartus_sh",
            "/opt/intelFPGA_lite/*/quartus/bin/quartus_sh",
            "/opt/altera/*/quartus/bin/quartus_sh",
            os.path.expanduser("~/intelFPGA/*/quartus/bin/quartus_sh"),
        ]


def normalize_path(path: str) -> str:
    """Convert Windows backslash paths to forward slashes (Tcl compatible)."""
    return path.replace("\\", "/")


def find_quartus(quartus_path: str | None = None) -> str:
    """Find the Quartus shell executable.

    Args:
        quartus_path: Explicit path, highest priority.

    Returns:
        Full path to quartus_sh executable (forward-slashed).

    Raises:
        FileNotFoundError: No Quartus installation found.
    """
    if quartus_path and os.path.isfile(quartus_path):
        return normalize_path(quartus_path)

    env_path = os.environ.get("QUARTUS_PATH")
    if env_path and os.path.isfile(env_path):
        return normalize_path(env_path)

    which = shutil.which("quartus_sh") or shutil.which("quartus_sh.exe")
    if which:
        return normalize_path(which)

    for pattern in _default_install_globs():
        matches = sorted(glob.glob(pattern), reverse=True)
        if matches:
            return normalize_path(matches[0])

    raise FileNotFoundError(
        "Quartus installation not found. "
        "Set QUARTUS_PATH environment variable, "
        "or ensure quartus_sh is in system PATH."
    )


def get_quartus_version(quartus_path: str) -> str:
    """Extract Quartus version from path (e.g. '21.1')."""
    parts = Path(quartus_path).parts
    for i, part in enumerate(parts):
        if part.isdigit() and "." in parts[i + 1] if i + 1 < len(parts) else False:
            return f"{part}.{parts[i + 1]}"
        if part[:2] == "20" and "." in part and "quartus" in str(parts).lower():
            continue
    # Search for version pattern in path
    for part in parts:
        if part[:2] == "20" and "." in part:
            return part
    return "unknown"
