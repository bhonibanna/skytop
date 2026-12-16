$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
python tools/standalone.py
if ($LASTEXITCODE) { throw "Runtime assembly failed" }
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /reference:System.Windows.Forms.dll /out:standalone\Skytop.exe tools\Launcher.cs
if ($LASTEXITCODE) { throw "Launcher compilation failed" }
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /Qp tools\Standalone.iss
if ($LASTEXITCODE) { throw "Installer compilation failed" }
