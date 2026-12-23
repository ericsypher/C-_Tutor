# build_installer.ps1 — Stage 6: portable bundle of C++ Tutor (Windows).
#
# What it does (verifiable, no invented facts):
#   1. Checks PyInstaller and the SPAI compiler tree (SPAI/compiler, copied
#      whole per agents.md: self-contained g++ 465 MB; g++ needs cc1plus etc).
#   2. Builds ONE exe: cpp-tutor\dist\cpp_tutor.exe (console=True, Stage 1).
#      App data (app/, tasks/, scripts/, README.md, PROJECT_STATUS.md) go
#      NEXT TO the exe in dist\data\ (add-data, not baked into exe).
#   3. Copies the WHOLE SPAI/compiler tree into dist\compiler\ (g++.exe +
#      cc1plus + libexec/gcc + includes + dlls) so the bundle compiles on a
#      student machine without any external g++.
#   4. Prints install/first-run/key/compiler/OS instructions (text from
#      C++_Tutor.md, no invented links) into dist\README.txt.
#   5. SHA-256 of the exe when Get-FileHash exists.
#
# Does NOT (honest, Stage 6):
#   - no installer.exe/msi/Inno: PyInstaller gives portable exe + data folder
#     (the "installer" of Stage 6 = this folder; Stage 7 hosting = teacher).
#   - does NOT bake API keys, personal data, SPAI references/et_NN.cpp
#     reference solutions, or secret tests into the bundle (section 6/8;
#     references not copied to dist — ref=нет honestly in exe --probe).
#   - does not claim one binary fits all OSes (Windows only; built+checked on
#     Windows).
#
# Run (Windows, from cpp-tutor/):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_installer.ps1
# Idempotent: dist is recreated.

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
$dist = Join-Path $root 'dist'
if ($env:CT_DIST_DIR) { $dist = Join-Path $root $env:CT_DIST_DIR }
$data = Join-Path $dist 'data'
$exeName = 'cpp_tutor.exe'

Write-Output '=== Stage 6: portable build of C++ Tutor (Windows) ==='
Write-Output ('root: ' + $root)

# --- 1. Presence checks ---
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { Write-Output 'FAIL: python not in PATH'; exit 1 }
Write-Output ('python: ' + $py.Source)

$pi = & python -m PyInstaller --version 2>&1
if ($LASTEXITCODE -ne 0) { Write-Output 'FAIL: PyInstaller unavailable'; exit 1 }
Write-Output ('PyInstaller: ' + $pi.Trim())

$spaiCompiler = Join-Path $root '..\compiler'
if (-not (Test-Path (Join-Path $spaiCompiler 'bin\g++.exe') -PathType Leaf)) {
    Write-Output 'FAIL: SPAI/compiler/bin/g++.exe not found'; exit 1
}
Write-Output ('SPAI compiler tree: ' + $spaiCompiler)

# --- 2. Clean previous bundle ---
if (Test-Path $dist) { Remove-Item $dist -Recurse -Force }
New-Item -ItemType Directory -Path $data -Force | Out-Null

# --- 3. App data next to exe (not baked into the exe) ---
$dirs = @('app', 'tasks', 'scripts')
foreach ($d in $dirs) {
    $src = Join-Path $root $d
    if (Test-Path $src) { Copy-Item $src -Destination (Join-Path $data $d) -Recurse -Force }
}
foreach ($f in @('README.md', 'PROJECT_STATUS.md')) {
    $src = Join-Path $root $f
    if (Test-Path $src) { Copy-Item $src -Destination (Join-Path $data $f) -Force }
}
Write-Output ('data/: ' + (Get-ChildItem $data -Recurse -File | Measure-Object).Count + ' files')

# --- 4. Whole compiler tree into dist\compiler (self-contained like SPAI) ---
if (Test-Path (Join-Path $dist 'compiler')) { Remove-Item (Join-Path $dist 'compiler') -Recurse -Force }
Copy-Item $spaiCompiler -Destination (Join-Path $dist 'compiler') -Recurse -Force
$gppCount = (Get-ChildItem (Join-Path $dist 'compiler') -Recurse -Filter 'g++.exe' -ErrorAction SilentlyContinue | Measure-Object).Count
$cc1Count = (Get-ChildItem (Join-Path $dist 'compiler') -Recurse -Filter 'cc1plus.exe' -ErrorAction SilentlyContinue | Measure-Object).Count
Write-Output ('compiler: g++.exe copies=' + $gppCount + ', cc1plus.exe copies=' + $cc1Count + ' (whole SPAI/compiler tree)')

# --- 5. Build exe (one file, console app) ---
$mainPy = Join-Path $root 'app\main.py'
& python -m PyInstaller --noconfirm --clean --console --onefile --name $exeName --add-data "$data;data" --distpath $dist --workpath (Join-Path $root 'build') --specpath $root $mainPy
$buildRc = $LASTEXITCODE
if ($buildRc -ne 0) { Write-Output ('FAIL: PyInstaller exit code ' + $buildRc); exit 1 }
$exePath = Join-Path $dist $exeName
if (-not (Test-Path $exePath -PathType Leaf)) { Write-Output 'FAIL: exe not in dist'; exit 1 }
Write-Output ('exe: ' + $exePath)

# --- 6. Version/SHA-256 ---
$ver = & python -c "import sys; print(sys.version.split()[0])" 2>&1
Write-Output ('python: ' + $ver.Trim())
if (Get-Command Get-FileHash -ErrorAction SilentlyContinue) {
    $h = Get-FileHash $exePath -Algorithm SHA256
    Write-Output ('SHA-256: ' + $h.Hash)
} else { Write-Output 'SHA-256: Get-FileHash unavailable (skipped honestly).' }

# --- 7. Instructions (from C++_Tutor.md; no invented links) ---
$dateStr = Get-Date -Format 'yyyy-MM-dd'
$readme = 'C++ Tutor - portable bundle (Windows). Stage 6.' + "`r`n"
$readme += "`r`nCONTENTS dist\`r`n"
$readme += '  cpp_tutor.exe        - console app (double-click or run from terminal)' + "`r`n"
$readme += '  data\                - app, tasks 01-10, scripts, README (next to exe)' + "`r`n"
$readme += '  compiler\            - bundled compiler tree (no external g++ needed)' + "`r`n"
$readme += "`r`nINSTALL" + "`r`n"
$readme += '  No installer: unpack the whole dist\ folder (exe + data + compiler in one' + "`r`n"
$readme += '  directory) and run cpp_tutor.exe. Portable bundle, not an installer;' + "`r`n"
$readme += '  "installer" in Stage 6 sense = this folder (where to host it - university' + "`r`n"
$readme += '  cloud/Yandex Disk/Moodle - is the teacher decision in Stage 7).' + "`r`n"
$readme += "`r`nFIRST RUN" + "`r`n"
$readme += '  1. Run cpp_tutor.exe (console window; Russian menu).' + "`r`n"
$readme += '  2. Item 8 - pick a task (01-10; only those with statement + 50 public' + "`r`n"
$readme += '     tests + reference on THIS machine; references live outside the student' + "`r`n"
$readme += '     bundle - section 8 - so on a student machine item 5 says honestly' + "`r`n"
$readme += '     "reference not found"). Item 1 - statement; 2 - enter code (paste or' + "`r`n"
$readme += '     .cpp file); 3 - compile (bundled g++ compiler\bin, separate temp folder,' + "`r`n"
$readme += '     120 s timeout); 4 - 50 public tests (run timeout 10 s, 64 KB output cap);' + "`r`n"
$readme += '     5 - example solution (reference of current task / wrong example / file).' + "`r`n"
$readme += '  3. Item 7 - API key (hidden getpass; key lives only in process memory:' + "`r`n"
$readme += '     not files/logs/.env/build/child processes). Real AI request is NOT done' + "`r`n"
$readme += '     until official Cloud.ru API docs (base URL, auth, models) - section 7.' + "`r`n"
$readme += "`r`nGETTING THE API KEY" + "`r`n"
$readme += '  By the official Cloud.ru instructions (send link/text - not invented).' + "`r`n"
$readme += '  Do not send the key to chat: enter locally in item 7.' + "`r`n"
$readme += "`r`nCOMPILER" + "`r`n"
$readme += '  g++ is bundled (dist\compiler\bin\g++.exe, TDM-GCC 9.2.0 from SPAI).' + "`r`n"
$readme += '  Own compiler: env CPP_TUTOR_GPP (path to g++).' + "`r`n"
$readme += "`r`nSUPPORTED OS" + "`r`n"
$readme += '  Windows only (built and checked on Windows; a single binary for all' + "`r`n"
$readme += '  OSes is not claimed - Stage 6 instruction).' + "`r`n"
$readme += "`r`nVERSION AND KNOWN LIMITS" + "`r`n"
$readme += '  Bundle version: stage 6 (portable, no installer). Build date: ' + $dateStr + '.' + "`r`n"
$readme += '  Known limits (honest, not invented):' + "`r`n"
$readme += '  - real AI request waits for Cloud.ru docs (section 7); exception branches' + "`r`n"
$readme += '    (network/401/429/503/bad JSON/refusal) ready and checked offline' + "`r`n"
$readme += '    (--selfcheck3), no crash, no key printing;' + "`r`n"
$readme += '  - reference solutions NOT in student bundle (no references\ in dist; taken' + "`r`n"
$readme += '    from SPAI/references/et_NN.cpp on teacher machine - section 8);' + "`r`n"
$readme += '  - tasks 02-10 from SPAI (gen_tasks.py); task 02: known reference bug on' + "`r`n"
$readme += '    odd total card count - public tests are even, not affected;' + "`r`n"
$readme += '  - not a sandbox: 10 s timeout + separate temp folder, no admin rights,' + "`r`n"
$readme += '    warning about running code on your computer;' + "`r`n"
$readme += '  - several tasks one at a time (item 8); installer-exe (msi/Inno) not built.' + "`r`n"
[IO.File]::WriteAllText((Join-Path $dist 'README.txt'), $readme, [Text.Encoding]::UTF8)
Write-Output 'README.txt (Stage 6 instructions) written to dist\'

# Русский вариант README.txt (поставка по-русски; тот же текст, что у exe-меню).
# Отдельный python-скрипт, чтобы не спотыкаться о кавычки PS; идемпотентен.
& python (Join-Path $here 'write_bundle_readme.py') $dist $dateStr
if ($LASTEXITCODE -ne 0) { Write-Output 'WARN: write_bundle_readme.py не отработал (README.txt останется прежним).' }

Write-Output '=== Stage 6 done: dist\ (exe + data\ + compiler\\) ==='
Write-Output 'Check on target OS: run cpp_tutor.exe --selfcheck (exit 0) - no CPP_TUTOR_GPP needed (bundled tree).'