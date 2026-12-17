$ErrorActionPreference = 'Stop'
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
$env:PYTHONHOME = 'Z:\invalid-python-home'
$env:PYTHONPATH = 'Z:\invalid-python-path'
$target = Join-Path $env:RUNNER_TEMP 'Skytop independent test'
$log = Join-Path $env:RUNNER_TEMP 'Skytop Install.log'
$installer = Start-Process .\dist\Skytop-Setup.exe -ArgumentList "/VERYSILENT /NORESTART /SUPPRESSMSGBOXES /DIR=`"$target`" /LOG=`"$log`"" -Wait -PassThru
if ($installer.ExitCode -ne 0) { Get-Content $log -Tail 12; throw "Installation failed" }
$runtime = Join-Path $target 'runtime\python.exe'
& $runtime -I -B -c @'
from pathlib import Path
import sys, tkinter, win32gui, win32api, pythoncom, comtypes.client, audioop, ssl
from skytop import app, voice, live, workflow, desktop, accessibility, wgc, watch
from PIL import Image, ImageGrab
root = Path(sys.executable).parent
assert all(Path(p).resolve().is_relative_to(root) for p in sys.path), sys.path
assert wgc.binding() and watch.row_engine()
desktop.setup()
tk = tkinter.Tk()
tk.update()
tk.destroy()
assert accessibility.client()
import subprocess, win32com.client
from skytop import handsfree
helper = root.parent / "SkytopListener.exe"
assert helper.is_file()
folder = win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
entries = handsfree.catalog(folder.Items())
print("VOICE_INSTALLED_COUNT", sum(v[0]=="installed" for v in entries.values()))
commands = handsfree.vocabulary(entries)
check = subprocess.run([str(helper), "--test-catalog"], input=("|".join(commands)+"\n").encode(),
    capture_output=True, timeout=35, creationflags=subprocess.CREATE_NO_WINDOW)
print("VOICE_CATALOG_TEST", check.returncode, check.stdout.decode(errors="replace")[:120])
assert check.returncode == 0
commands["open chrome"] = ("chrome", None)
stream = subprocess.run([str(helper), "--test-stream"], input=("|".join(commands)+"\n").encode(),
    capture_output=True, timeout=35, creationflags=subprocess.CREATE_NO_WINDOW)
peaks = [int(line[5:]) for line in stream.stdout.decode().splitlines() if line.startswith("PEAK ")]
print("STREAM_RESULT", stream.returncode, stream.stdout.decode()[:650], stream.stderr.decode(errors="replace")[:250])
print("MIC_STREAM", len(peaks), max(peaks, default=0))
assert peaks and max(peaks) > 120
heard = [line for line in stream.stdout.decode().splitlines() if line.startswith("HEARD ")]
print("STREAM_CHECK", stream.returncode, heard, stream.stdout.decode().splitlines()[-6:])
assert stream.returncode == 0 and heard == ["HEARD open chrome", "HEARD open youtube"]
import multiprocessing
import struct, time
pcm = subprocess.check_output([str(helper), "--fixture", "-1"],timeout=20)
assert len(pcm)>64000
with subprocess.Popen([str(root.parent / "SkytopASR.exe")], cwd=root.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
    assert proc.stdout.readline().strip()==b'READY'
    for clip in [pcm[:64000],pcm[64000:128000]]:
        begin=time.monotonic()
        proc.stdin.write(struct.pack("<I",len(clip)//2)+clip)
        proc.stdin.flush()
        print("WHISPER_TEST",proc.stdout.readline(),int(1000*(time.monotonic()-begin)))
    proc.stdin.close()
    assert proc.wait(timeout=10)==0
# command fixture
from skytop import command_voice
print("WHISPER_CPU",command_voice.decoder(root.parent).name)
assert (root.parent / "SkytopASR-fast.exe").is_file()
with subprocess.Popen([str(command_voice.decoder(root.parent)), "--hi"],cwd=root.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as hi:
    assert hi.stdout.readline().strip()==b"READY"
    hi.stdin.close()
    assert hi.wait(timeout=10)==0
print("WHISPER_HINDI_READY")
# Use separate ephemeral keys, never the interactive profile.
from skytop import assistant
import uuid
assistant.PROFILE = "Skytop.Test." + uuid.uuid4().hex
assistant.STUDY = "Skytop.Test." + uuid.uuid4().hex
try:
    assistant.memory("save","Test User")
    assert "Test User" in assistant.memory("recall")
    assistant.study("save_study","open chrome and notepad")
    assert assistant.study("start")==("open chrome","open notepad")
    print("PROFILE_CHECK_OK")
finally:
    assistant.memory("forget")
    assistant.study("forget_study")
executed=[]
commands["open google chrome"]=commands["open chrome"]
result=command_voice.run(helper,-1,commands,lambda:False,lambda msg:print("WHISPER_PIPE",msg),lambda value:None,False,executed.append,fixture=True)
print("WHISPER_RESULT",result,[x[0] for x in executed])
assert result == "Fixture complete"
assert executed==[commands["open chrome"], commands["open youtube"], ("chrome_site", handsfree.SITES["youtube"])]
# Re-run all three through the installed listener at a quiet laptop level.
import io
original_capture = command_voice.capture
def soft_capture(pipe, inbox, meter, done):
    raw = pipe.read()
    soft = audioop.mul(raw,2,420/audioop.max(raw,2))
    original_capture(io.BytesIO(soft),inbox,meter,done)
command_voice.capture = soft_capture
quiet_actions=[]
result=command_voice.run(helper,-1,commands,lambda:False,lambda msg:print("QUIET_PIPE",msg),lambda value:None,False,quiet_actions.append,fixture=True)
print("WHISPER_QUIET",result,[x[0] for x in quiet_actions])
assert result=="Fixture complete" and quiet_actions==executed
command_voice.capture = original_capture
search_actions=[]
result=command_voice.run(helper,-2,commands,lambda:False,lambda msg:print("WHISPER_SEARCH",msg),lambda value:None,False,search_actions.append,fixture=True)
print("WHISPER_SEARCH",result,search_actions)
assert result=="Fixture complete" and search_actions==[("search",("youtube","java tutorials"))]
ctx = multiprocessing.get_context("spawn")
child = ctx.Process(target=watch.row_engine)
child.start()
child.join(15)
if child.is_alive():
    child.terminate()
    raise RuntimeError("Child runtime stalled")
assert child.exitcode == 0
child.close()
print("STANDALONE_IMPORTS", sys.version, root)
'@
if ($LASTEXITCODE) { throw "Private runtime checks failed" }
foreach ($folder in @('DesktopDirectory','Programs')) {
    $link = Join-Path ([Environment]::GetFolderPath($folder)) 'Skytop.lnk'
    if (!(Test-Path $link)) { throw "Missing shortcut $folder" }
}
$launcher = Start-Process "$target\Skytop.exe" -PassThru
$until = [DateTime]::UtcNow.AddSeconds(20)
do {
    Start-Sleep -Milliseconds 250
    $app = Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq "$target\runtime\pythonw.exe" -and $_.MainWindowTitle -like "Skytop*Workspace" } | Select-Object -First 1
} until ($app -or $launcher.HasExited -or [DateTime]::UtcNow -gt $until)
if (!$app) { throw "Standalone window did not appear" }
if (!$app.CloseMainWindow() -or !$launcher.WaitForExit(12000) -or $launcher.ExitCode -ne 0) { throw "Standalone shutdown failed" }
$remove = Start-Process "$target\unins000.exe" -ArgumentList '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES' -Wait -PassThru
if ($remove.ExitCode -ne 0 -or (Test-Path $runtime)) { throw "Uninstall failed" }
$digest = (Get-FileHash .\dist\Skytop-Setup.exe -Algorithm SHA256).Hash.ToLower()
"$digest  Skytop-Setup.exe" | Set-Content -Encoding ascii .\dist\SHA256SUMS.txt
foreach ($folder in @('DesktopDirectory','Programs')) {
    if (Test-Path (Join-Path ([Environment]::GetFolderPath($folder)) 'Skytop.lnk')) { throw "Shortcut left behind" }
}
Write-Output "STANDALONE_SHA256 $digest"
