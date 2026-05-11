#!/usr/bin/env python3
"""
Install Astral uv using the same command on Windows, macOS, and Linux:

    python .shared_context/install_uv.py

Requires Python 3 on PATH (stdlib only). If you have no Python yet, use:
  - Windows: .shared_context/install-uv.ps1 or irm https://astral.sh/uv/install.ps1 | iex
  - macOS/Linux: bash .shared_context/install-uv.sh
"""

from __future__ import annotations

import shutil
import subprocess
import sys

INSTALL_SH = "https://astral.sh/uv/install.sh"
INSTALL_PS1 = "https://astral.sh/uv/install.ps1"


def main() -> int:
    if sys.platform == "win32":
        ps = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
        if not ps:
            print("error: PowerShell not found on PATH.", file=sys.stderr)
            print("Install PowerShell or run manually:", file=sys.stderr)
            print(f"  irm {INSTALL_PS1} | iex", file=sys.stderr)
            return 1
        cmd = [
            ps,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f"iex (irm '{INSTALL_PS1}')",
        ]
        print(f"Running: {ps} (official Windows uv installer)")
        return subprocess.call(cmd)

    sh = shutil.which("sh") or "/bin/sh"
    curl = shutil.which("curl")
    if not curl:
        print("error: curl not found on PATH.", file=sys.stderr)
        print("Install curl, then re-run, or use:", file=sys.stderr)
        print(f"  curl -LsSf {INSTALL_SH} | sh", file=sys.stderr)
        return 1

    cmd = [sh, "-c", f"curl -LsSf '{INSTALL_SH}' | sh"]
    print("Running: curl … | sh (official Unix uv installer)")
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
