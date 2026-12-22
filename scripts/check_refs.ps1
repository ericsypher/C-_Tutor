$ErrorActionPreference = "Continue"
$g  = "C:\Users\Teacher\SPAI\compiler\bin\g++.exe"
$ref = "C:\Users\Teacher\SPAI\references"
$t  = "C:\Users\Teacher\AppData\Local\Temp\opencode"
foreach ($p in @("et_01","et_02","et_04","et_05","et_09")) {
    $e = Join-Path $t ($p + ".exe")
    & $g (Join-Path $ref ($p + ".cpp")) "-std=c++17" "-O2" "-o" $e 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Output ("COMPILE-FAIL " + $p) } else { Write-Output ("OK " + $p) }
}
Write-Output "=== et09: input '3 1 2 100'. spec median of sorted [1,2,100] = 2. ref gives:"
"3 1 2 100" | & (Join-Path $t "et_09.exe") 2>&1
Write-Output "=== et09: input '4 1 2 100 3'. spec middle of sorted = 3. ref gives:"
"4 1 2 100 3" | & (Join-Path $t "et_09.exe") 2>&1
Write-Output "=== et02: input '3 3 1 2 3' (9 cards, odd total). known break bug:"
"3 3 1 2 3" | & (Join-Path $t "et_02.exe") 2>&1
Write-Output "=== et02: input '1 1 5' (1x1 grid):"
"1 1 5" | & (Join-Path $t "et_02.exe") 2>&1
Write-Output "=== et04: non-pattern 5 lines '0000 1111 0000 1111 0000' -> fallback 9:"
"0000 1111 0000 1111 0000" | & (Join-Path $t "et_04.exe") 2>&1
Write-Output "=== et01: empty string (kol=0, division by zero):"
"" | & (Join-Path $t "et_01.exe") 2>&1
Write-Output "=== et05: 1000 random ints, bubble O(n^2) sanity (must not hang):"
$b = (1..1000 | ForEach-Object { Get-Random -Minimum 1 -Maximum 100000 }) -join ' '
("1000 " + $b) | & (Join-Path $t "et_05.exe") 2>&1
Write-Output "=== et05 correctness: '5 1 1 2 2' -> unique count 2:"
"5 1 1 2 2" | & (Join-Path $t "et_05.exe") 2>&1