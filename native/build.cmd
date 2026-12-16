@echo off
setlocal
cd /d "%~dp0.."
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT exit /b 1
call "%VSROOT%\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
if errorlevel 1 exit /b 1
rustc --edition=2021 --test native\vision.rs -o vision_tests.exe
if errorlevel 1 exit /b 1
.\vision_tests.exe
if errorlevel 1 exit /b 1
rustc --edition=2021 --crate-type cdylib -C opt-level=3 -C panic=abort native\vision.rs -o skytop\skytop_vision.dll
if errorlevel 1 exit /b 1
cl /nologo /std:c++20 /EHsc /O2 /MT /LD /guard:cf /permissive- native\capture.cpp /link /DYNAMICBASE /NXCOMPAT /guard:cf /OUT:skytop\skytop_capture.dll windowsapp.lib d3d11.lib dwmapi.lib user32.lib
exit /b %errorlevel%
