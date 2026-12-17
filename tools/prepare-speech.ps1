$ErrorActionPreference = 'Stop'
$rev = "4979e04f5dcaccb36057e059bbaed8a2f5288315"
$weights = 'standalone/speech.bin'
curl.exe -fsSL --retry 3 --max-time 120 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en-q5_1.bin' -o $weights
if ($LASTEXITCODE -or (Get-FileHash $weights).Hash -ne 'c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b') { throw 'WHISPER model integrity failed' }
curl.exe -fsSL --retry 3 --max-time 120 "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny-q5_1.bin" -o standalone/speech-hi.bin
if ($LASTEXITCODE -or (Get-FileHash standalone/speech-hi.bin).Hash -ne "818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7") { throw "WHISPER multilingual integrity failed" }
$src = Join-Path $env:RUNNER_TEMP 'skytop-asr'
git init -q $src
git -C $src fetch --depth=1 https://github.com/ggml-org/whisper.cpp.git $rev
if ($LASTEXITCODE) { throw 'WHISPER checkout failed' }
git -C $src checkout --detach FETCH_HEAD
if ($LASTEXITCODE -or (git -C $src rev-parse HEAD) -ne $rev) { throw 'WHISPER source mismatch' }
Copy-Item "$src/LICENSE" standalone/whisper-cpp-LICENSE.txt
Copy-Item licenses/Whisper-MIT.txt standalone/Whisper-MIT.txt
Copy-Item native/command_asr.cpp $src
Add-Content -Path "$src/CMakeLists.txt" -Value @'

add_executable(SkytopASR command_asr.cpp)
target_link_libraries(SkytopASR PRIVATE whisper)
'@
foreach ($variant in @('baseline','avx2')) {
    $fast = if ($variant -eq 'avx2') { 'ON' } else { 'OFF' }
    $name = if ($variant -eq 'avx2') { 'SkytopASR-fast.exe' } else { 'SkytopASR.exe' }
cmake -S $src -B "$src/$variant" -A x64 -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF "-DGGML_AVX2=$fast" "-DGGML_FMA=$fast" "-DGGML_F16C=$fast" -DGGML_BMI2=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=OFF -DWHISPER_BUILD_SERVER=OFF
if ($LASTEXITCODE) { throw 'WHISPER configure failed' }
cmake --build "$src/$variant" --config Release --target SkytopASR --parallel 4
if ($LASTEXITCODE) { throw 'WHISPER compilation failed' }
$exe = Get-ChildItem "$src/$variant" -Recurse -Filter SkytopASR.exe | Select-Object -First 1
Copy-Item $exe.FullName "standalone/$name"
}
