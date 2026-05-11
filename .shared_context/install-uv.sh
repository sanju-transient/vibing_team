#!/usr/bin/env bash
# Install Astral uv on macOS, Linux, or Windows (Git Bash / MSYS / Cygwin).
#
# Usage (from repo root):
#   bash .shared_context/install-uv.sh
#
# Same installer everywhere (if Python is on PATH):
#   python .shared_context/install_uv.py
#
# Windows without Bash/Python — use:
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\.shared_context\install-uv.ps1

set -euo pipefail

UV_INSTALL_SH_URL="https://astral.sh/uv/install.sh"
UV_INSTALL_PS1_URL="https://astral.sh/uv/install.ps1"

is_windows_shell() {
  case "$(uname -s 2>/dev/null || true)" in
  MINGW* | MSYS* | CYGWIN* | UWIN*) return 0 ;;
  esac
  # Git Bash often sets OS=Windows_NT
  case "${OS:-}" in
  Windows_NT) return 0 ;;
  esac
  return 1
}

install_via_posix_sh() {
  if ! command -v curl >/dev/null 2>&1; then
    echo "error: curl is required for this installer (macOS/Linux/WSL)." >&2
    echo "Install curl, or use PowerShell on Windows: irm ${UV_INSTALL_PS1_URL} | iex" >&2
    exit 1
  fi
  echo "Installing uv via ${UV_INSTALL_SH_URL} ..."
  curl -LsSf "${UV_INSTALL_SH_URL}" | sh
}

install_via_powershell() {
  local ps_cmd="powershell.exe"
  if command -v "${ps_cmd}" >/dev/null 2>&1; then
    :
  elif [[ -n "${SYSTEMROOT:-}" ]]; then
    # Git Bash: SYSTEMROOT is often C:\Windows — normalize for test/exec
    local sysroot="${SYSTEMROOT//\\//}"
    if [[ -f "${sysroot}/System32/WindowsPowerShell/v1.0/powershell.exe" ]]; then
      ps_cmd="${sysroot}/System32/WindowsPowerShell/v1.0/powershell.exe"
    fi
  fi
  if ! command -v "${ps_cmd}" >/dev/null 2>&1 && [[ ! -f "${ps_cmd}" ]]; then
    echo "error: could not find PowerShell to install uv on Windows." >&2
    echo "Open PowerShell and run: irm ${UV_INSTALL_PS1_URL} | iex" >&2
    exit 1
  fi
  echo "Installing uv via PowerShell (${UV_INSTALL_PS1_URL}) ..."
  "${ps_cmd}" -NoProfile -ExecutionPolicy Bypass -Command "irm '${UV_INSTALL_PS1_URL}' | iex"
}

main() {
  if is_windows_shell; then
    install_via_powershell
  else
    install_via_posix_sh
  fi

  echo ""
  echo "Done. Open a new terminal if \`uv\` is not on PATH, then verify:"
  echo "  uv --version"
}

main "$@"
