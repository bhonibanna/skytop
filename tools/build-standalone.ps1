$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
python tools/standalone.py
if ($LASTEXITCODE) { throw "Runtime assembly failed" }
& .\tools\prepare-speech.ps1
$speech = Get-ChildItem "$env:WINDIR\Microsoft.NET\assembly\GAC_MSIL\System.Speech" -Filter System.Speech.dll -Recurse | Select-Object -First 1
if (!$speech) { throw 'System.Speech missing' }
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 "/reference:$($speech.FullName)" /out:standalone\SkytopListener.exe tools\Listener.cs tools\MicStream.cs
if ($LASTEXITCODE) { throw 'Listener compilation failed' }
& .\standalone\SkytopListener.exe --test
if ($LASTEXITCODE) { throw 'Speech grammar test failed' }
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /reference:System.Windows.Forms.dll /out:standalone\Skytop.exe tools\Launcher.cs
if ($LASTEXITCODE) { throw "Launcher compilation failed" }
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /Qp tools\Standalone.iss
if ($LASTEXITCODE) { throw "Installer compilation failed" }
