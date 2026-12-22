# verify_tests.ps1 — генерация/проверка тестов по задачам из problems/
# Запуск:  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify_tests.ps1
# Требует:  problems/, references/et_NN.cpp, compiler/bin/g++.exe, tests/
#
# Гарантии:
#  * в каждой tests/NN не менее 50 пар MM.in/MM.out (иначе FAIL TOO-FEW-PAIRS);
#  * все числа в тестах <= 1e9 (иначе VALUE-CAP VIOLATION);
#  * якорные пары (из conditions) — ожидаемые выводы из условия, файлы НЕ перезаписываются
#    (существует и совпадает -> skip; существует и отличается -> SKIP+предупреждение, правка не наша);
#  * bulk-входы генерируются детерминированно (Gen-In) и тоже не перезаписываются при совпадении;
#  * bulk-выходы (.out) — golden master от текущей эталонной программы: перезаписываются всегда
#    (отражают текущий эталон; якоря остаются фиксированной проверкой против условия);
#  * источник истины для якорей — conditions, не эталон: расхождение эталона с якорем = FAIL
#    (сигнал возможной ошибки эталона).

$ErrorActionPreference = "Continue"
$root     = Split-Path -Parent $PSScriptRoot
$compiler = Join-Path $root "compiler\bin\g++.exe"
$refDir   = Join-Path $root "references"
$testRoot = Join-Path $root "tests"
$tmp      = Join-Path $env:LOCALAPPDATA "Temp\opencode"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null

function Norm($s) {
    if ($null -eq $s) { return "" }
    return ($s -replace '[\r\n\t ]+$','').TrimStart()
}

function Content-Eq($path, $val) {
    if (-not (Test-Path $path)) { return $false }
    $ex = (Get-Content $path -Raw -ErrorAction SilentlyContinue)
    if ($null -eq $ex) { $ex = "" }
    return ($ex.TrimEnd("`r","`n") -eq $val)
}

function Write-Anchor-InOut($dir, $num, $inVal, $outVal) {
    $inPath  = Join-Path $dir ("{0:D2}.in" -f $num)
    $outPath = Join-Path $dir ("{0:D2}.out" -f $num)
    if (Test-Path $inPath) {
        if (-not (Content-Eq $inPath $inVal)) { Write-Output ("SKIP anchor (differs, not overwriting): {0}" -f $inPath) }
    } else { Set-Content -Path $inPath -Value $inVal -NoNewline -Encoding utf8 }
    if (Test-Path $outPath) {
        if (-not (Content-Eq $outPath $outVal)) { Write-Output ("SKIP anchor (differs, not overwriting): {0}" -f $outPath) }
    } else { Set-Content -Path $outPath -Value $outVal -NoNewline -Encoding utf8 }
}

function Write-Bulk($dir, $num, $inVal, $outVal) {
    $inPath  = Join-Path $dir ("{0:D2}.in" -f $num)
    $outPath = Join-Path $dir ("{0:D2}.out" -f $num)
    if (Test-Path $inPath) {
        if (-not (Content-Eq $inPath $inVal)) { Write-Output ("SKIP bulk-in (differs, not overwriting): {0}" -f $inPath) }
    } else { Set-Content -Path $inPath -Value $inVal -NoNewline -Encoding utf8 }
    [System.IO.File]::WriteAllText($outPath, $outVal, (New-Object System.Text.UTF8Encoding($false)))
    if ($outVal -eq "") { Write-Output ("WARN bulk-out empty: {0}" -f $outPath) }
}

function Check-ValueCap {
    $viol = 0
    Get-ChildItem -Recurse -File $testRoot -Include *.in,*.out | ForEach-Object {
        $raw = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
        if ($null -eq $raw) { $raw = "" }
        $tok = [regex]::Matches([string]$raw, '[-+]?\d[\d.]*') | ForEach-Object { $_.Value }
        foreach ($t in $tok) {
            $v = 0.0
            if ([double]::TryParse($t, [Globalization.NumberStyles]::Float,
                [Globalization.CultureInfo]::InvariantCulture, [ref]$v)) {
                if ($v -gt 1e9) { Write-Output ("VALUE-CAP VIOLATION {0}: {1}" -f $_.Name, $v); $viol++ }
            }
        }
    }
    return $viol
}

# --- якорные примеры из conditions (ожидаемые — из условия) ---
$anchors = @{
  "01" = @(@{i='adac'; o='0.50'}, @{i='adramatica'; o='0.40'}, @{i='aaaa'; o='1.00'}, @{i='abc'; o='0.33'})
  "02" = @(@{i='2 2 1 2 2 1'; o='10'}, @{i='3 4 1 5 4 0 4 0 2 -5 2 5 1 -5'; o='42'}, @{i='2 1 7 7'; o='4'})
  "03" = @(@{i='100 1.2 3'; o='103.64'}, @{i='5000 0.8 12'; o='5501.69'}, @{i='100 0 1'; o='100.00'})
  "04" = @(@{i="1111`n1001`n1001`n1001`n1111"; o='0'}, @{i="1111`n0001`n1111`n0001`n1111"; o='3'})
  "05" = @(@{i='5 32 8 4 9 8'; o='4'}, @{i='10 1 7 3 9 6 3 6 3 21 1'; o='6'}, @{i='3 5 5 5'; o='1'}, @{i='4 1 2 3 4'; o='4'})
  "06" = @(@{i='10:10 5 12:40 10'; o='12:50'}, @{i='11:40 5 12:35 15 23:15 50'; o='00:05'})
  "07" = @(@{i='545'; o='545'}, @{i='523'; o='343'}, @{i='646'; o='565'})
  "08" = @(@{i='TAKE 4 ABLE MATE LOOK FAKE'; o='AKE3AE2E10'}, @{i='SUM 3 RUM DAM FUN'; o='UM2M1U1'})
  "09" = @(@{i='9 3 8 6 11 14 15 17 5 4'; o='10'}, @{i='6 4 5 18 5 120 2'; o='61'}, @{i='3 1 2 3'; o='2'})
  "10" = @(@{i='4'; o='7'}, @{i='5'; o='15'})
}

# --- шаблоны цифр для 04 (отображаются на цифры 0..9, как в et_04.cpp) ---
$pat04 = @(
  "1111`n1001`n1001`n1001`n1111", "0001`n0001`n0001`n0001`n0001",
  "1111`n0001`n1111`n1000`n1111", "1111`n0001`n1111`n0001`n1111",
  "1001`n1001`n1111`n0001`n0001", "1111`n1000`n1111`n0001`n1111",
  "1111`n1000`n1111`n1001`n1111", "1111`n0001`n0001`n0001`n0001",
  "1111`n1001`n1111`n1001`n1111", "1111`n1001`n1111`n1000`n1111")

# --- bulk-генератор входов (детерминированный, значения <= 1e9) ---
function Gen-In { param($nn, $idx)
  switch ($nn) {
    "01" { $ch = [char](97 + ($idx % 3)); return [string]::new($ch, ($idx % 7) + 1) }
    "02" { if ($idx % 2 -eq 1) { return "2 1 {0} {0}" -f (100 + $idx) } else { return "2 1 {0} {1}" -f (100 + $idx), (200 + $idx) } }
    "03" { return "{0} 1.2 {1}" -f (100 + $idx), (1 + ($idx % 12)) }
    "04" { return $pat04[($idx - 1) % 10] }
    "05" { $v = 100 + $idx; return "5 {0} {1} {2} {0} {3}" -f $v, ($v+1), ($v+2), ($v+3) }
    "06" { $h1 = 1 + ($idx % 11); $m1 = ($idx % 6) * 10; $s1 = ($idx % 9) + 1
           $h2 = 1 + (($idx + 3) % 11); $m2 = (($idx + 1) % 6) * 10
           return "{0:D2}:{1:D2} {2:D1} {3:D2}:{4:D2} {5:D2}" -f $h1,$m1,$s1,$h2,$m2,10 }
    "07" { return (100 + $idx).ToString() }
    "08" { $c1 = [string]::new([char](65 + ($idx % 26)), 3); $c2 = [string]::new([char](75 + ($idx % 26)), 4)
           return "TAKE 2 {0} {1}" -f $c1, $c2 }
    "09" { $n = 3 + ($idx % 4); $vals = @(); for ($j=1; $j -le $n; $j++) { $vals += ($j * 100 + $idx) }
           return ($n.ToString() + " " + ($vals -join " ")) }
    "10" { $d = if ($idx % 2 -eq 1) { '4' } else { '5' }
           $l = ($idx % 3); $r = ($idx % 2)
           return (" " * $l) + $d + (" " * $r) }
  }
}

# --- bulk-выходы: "digit" = жёсткое правило (04 отображение паттерн->цифра), иначе "" -> golden ---
function Gen-Out-Bulk { param($nn, $idx)
  switch ($nn) {
    "04" { return (($idx - 1) % 10).ToString() }
    "05" { return "4" }
    "10" { $d = if ($idx % 2 -eq 1) { '7' } else { '15' }; return $d }
    default { return "" }   # 01,02,03,06,07,08,09 — golden от эталона
  }
}

# ============================================================
$failures = 0; $cases = 0
Get-ChildItem -Directory $testRoot | Sort-Object Name | ForEach-Object {
    $nn  = $_.Name
    $dir = $_.FullName
    $cpp = Join-Path $refDir ("et_" + $nn + ".cpp")
    $exe = Join-Path $tmp ("ref_" + $nn + ".exe")
    if (-not (Test-Path $cpp)) { Write-Output ("NO-REFERENCE et_" + $nn); $failures++; return }

    & $compiler $cpp -std=c++17 -O2 -o $exe 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Output ("COMPILE-FAIL et_" + $nn); $failures++; return }

    # 1) якорные пары (ожидаемые из условия) — файлы не перезаписываются
    $aIdx = 1
    foreach ($ex in $anchors[$nn]) {
        Write-Anchor-InOut $dir $aIdx $ex.i $ex.o
        $aIdx++
    }
    $anchorCount = $anchors[$nn].Count

    # 2) bulk: гарантируем >= 50 файлов .in (skip-если-совпадает)
    foreach ($num in (($anchorCount + 1)..50)) {
        $k    = $num - $anchorCount
        $inVal = Gen-In $nn $k
        $inPath  = Join-Path $dir ("{0:D2}.in" -f $num)
        $outPath = Join-Path $dir ("{0:D2}.out" -f $num)
        if (Test-Path $inPath) {
            if (-not (Content-Eq $inPath $inVal)) { Write-Output ("SKIP bulk-in (differs, not overwriting): {0}" -f $inPath) }
        } else { Set-Content -Path $inPath -Value $inVal -NoNewline -Encoding utf8 }
    }

    # 3) bulk-выходы: ВСЕГДА пересобираем golden от текущего эталона (читаем реальный .in с диска)
    foreach ($num in (($anchorCount + 1)..50)) {
        $k = $num - $anchorCount
        $inPath  = Join-Path $dir ("{0:D2}.in" -f $num)
        $outPath = Join-Path $dir ("{0:D2}.out" -f $num)
        $hard = Gen-Out-Bulk $nn $k
        if ($hard -ne "") {
            Set-Content -Path $outPath -Value $hard -NoNewline -Encoding utf8
        } elseif (Test-Path $inPath) {
            $g = Norm (Get-Content $inPath -Raw -ErrorAction SilentlyContinue | & $exe 2>$null | Out-String)
            Set-Content -Path $outPath -Value $g -NoNewline -Encoding utf8
        } else {
            Set-Content -Path $outPath -Value "" -NoNewline -Encoding utf8
        }
    }
}

# 3) подсчёт пар и прогон верификации
Get-ChildItem -Directory $testRoot | Sort-Object Name | ForEach-Object {
    $nn  = $_.Name
    $dir = $_.FullName
    $nIn  = (Get-ChildItem $dir -Filter *.in  -ErrorAction SilentlyContinue).Count
    $nOut = (Get-ChildItem $dir -Filter *.out -ErrorAction SilentlyContinue).Count
    if ($nIn -lt 50 -or $nOut -lt 50) {
        Write-Output ("TOO-FEW-PAIRS {0}: in={1} out={2} (need >= 50)" -f $nn, $nIn, $nOut); $failures++
    }
    $exe = Join-Path $tmp ("ref_" + $nn + ".exe")
    if (-not (Test-Path $exe)) { return }
    Get-ChildItem $dir -Filter *.in | Sort-Object Name | ForEach-Object {
        $outPath = $_.FullName -replace '\.in$', '.out'
        $cases++
        $expected = if (Test-Path $outPath) { Norm (Get-Content $outPath -Raw -ErrorAction SilentlyContinue) } else { "" }
        $actual   = Norm (Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue | & $exe 2>$null | Out-String)
        if ($actual -eq $expected) { Write-Output ("PASS {0}/{1}" -f $nn, $_.Name) }
        else { Write-Output ("FAIL {0}/{1}: expected [{2}] actual [{3}]" -f $nn, $_.Name, $expected, $actual); $failures++ }
    }
}

$cap = Check-ValueCap
if ($cap -gt 0) { $failures += $cap }
Write-Output ("--- cases: {0}, failures: {1} ---" -f $cases, $failures)
exit $(if ($failures -gt 0) { 1 } else { 0 })