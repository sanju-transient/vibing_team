#Requires -Version 5.1
<#
.SYNOPSIS
    Installs Astral uv on Windows using PowerShell only (no Bash required).

.DESCRIPTION
    Fetches and runs the official installer from https://astral.sh/uv/install.ps1

.EXAMPLE
    From the repository root (PowerShell):

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
    .\.shared_context\install-uv.ps1

.EXAMPLE
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\.shared_context\install-uv.ps1

.EXAMPLE
    Cross-platform (Windows/macOS/Linux) if Python is on PATH:

    python .shared_context/install_uv.py
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$installUrl = 'https://astral.sh/uv/install.ps1'
Write-Host "Installing uv via $installUrl ..."
iex (irm $installUrl)

Write-Host ''
Write-Host 'Done. Open a new terminal if uv is not on PATH, then run: uv --version'
