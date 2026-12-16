# Local development installation. No elevation, global pip or persistent system changes.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [string]$Python = "python",
    [switch]$Offline
)
$ErrorActionPreference = "Stop"
$source = Split-Path -Parent $PSScriptRoot
$dest = [IO.Path]::GetFullPath($Destination)
$manifest = Join-Path $source 'SHA256SUMS'
$verified = @{}
if (Test-Path -LiteralPath $manifest) {
    foreach ($line in (Get-Content -LiteralPath $manifest)) {
        if ($line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9._/-]+)$') { throw "Invalid manifest entry" }
        $digest = $Matches[1]
        $name = $Matches[2]
        if ($name.StartsWith('/') -or $name.Contains('..') -or $verified.ContainsKey($name)) {
            throw "Invalid path in preview manifest"
        }
        $file = Join-Path $source $name
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $digest) {
            throw "Preview integrity check failed"
        }
        $verified[$name] = $true
    }
    foreach ($required in @('windows.lock','tools/install.ps1','skytop/app.py','skytop/skytop_capture.dll','skytop/skytop_vision.dll')) {
        if (!$verified.ContainsKey($required)) { throw "Incomplete preview" }
    }
    foreach ($module in (Get-ChildItem -LiteralPath (Join-Path $source 'skytop') -File -Filter '*.py')) {
        if (!$verified.ContainsKey("skytop/$($module.Name)")) { throw "Unexpected module" }
    }
}
if (Test-Path -LiteralPath $dest) { throw "Use a new directory for each build" }
function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Installation command failed with exit $LASTEXITCODE" }
}
Invoke-Checked $Python @("-I","-c","import sys,platform,tkinter; assert sys.version_info[:2]==(3,12) and sys.platform=='win32' and platform.machine()=='AMD64' and sys.maxsize>2**32")
New-Item -ItemType Directory -Path $dest | Out-Null
Invoke-Checked $Python @("-I","-m","venv",(Join-Path $dest 'runtime'))
$exe = Join-Path $dest "runtime\Scripts\python.exe"
$pipArgs = @("-I","-m","pip","--isolated","install","--disable-pip-version-check","--only-binary=:all:","--require-hashes","-r",(Join-Path $source "windows.lock"))
if ($Offline) { $pipArgs += @("--no-index","--find-links",(Join-Path $source "wheels")) }
Invoke-Checked $exe $pipArgs
Invoke-Checked $exe @("-I","-m","pip","check")
$site = Join-Path $dest "runtime\Lib\site-packages\skytop"
New-Item -ItemType Directory -Path $site | Out-Null
Get-ChildItem -LiteralPath (Join-Path $source 'skytop') -File -Filter '*.py' | Copy-Item -Destination $site
$vision = Join-Path $source 'skytop\skytop_vision.dll'
if (Test-Path -LiteralPath $vision) { Copy-Item -LiteralPath $vision -Destination $site }
$dll = Join-Path $source 'skytop\skytop_capture.dll'
if (Test-Path -LiteralPath $dll) { Copy-Item -LiteralPath $dll -Destination $site }
foreach ($name in @('LICENSE','THIRD_PARTY.md','licenses','windows.lock','README.md')) {
    Copy-Item -LiteralPath (Join-Path $source $name) -Destination $dest -Recurse
}
Invoke-Checked $exe @("-I","-c","import skytop.app, skytop.conversation, PIL.ImageGrab, win32gui, comtypes.client, pythoncom, tkinter")
@'
@echo off
setlocal
"%~dp0runtime\Scripts\pythonw.exe" -I -m skytop.app
'@ | Set-Content -LiteralPath (Join-Path $dest "Skytop.cmd") -Encoding ascii
Write-Output "Installed in $dest"
