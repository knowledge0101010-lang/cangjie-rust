<#
.SYNOPSIS
    창제(Cangjie) SDK + cjpm 툴체인이 이 Windows PC에서 실제로 동작하는지 검증합니다.

.DESCRIPTION
    설치 여부만 보는 것이 아니라, cjc 컴파일 -> 실행, cjpm init -> build,
    LSP stdio initialize 까지 실제로 돌려 봅니다.
    Cursor 확장(cangjie-forge)의 `Cangjie: Doctor` 명령과 같은 항목을 CLI에서 확인하는 용도입니다.

.PARAMETER SdkHome
    Cangjie SDK 루트. 기본값은 $env:CANGJIE_HOME, 없으면 C:\cangjie.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\verify-windows.ps1
    powershell -ExecutionPolicy Bypass -File scripts\verify-windows.ps1 -SdkHome 'D:\sdk\cangjie'
#>
[CmdletBinding()]
param(
    [string]$SdkHome = $(if ($env:CANGJIE_HOME) { $env:CANGJIE_HOME } else { 'C:\cangjie' })
)

$ErrorActionPreference = 'Stop'
# Windows 콘솔 기본 코드페이지(CP949)에서도 한글이 깨지지 않도록 UTF-8 출력 고정.
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
$failures = New-Object System.Collections.Generic.List[string]

function Write-Check {
    param([string]$Name, [bool]$Ok, [string]$Detail = '')
    $mark = if ($Ok) { 'OK  ' } else { 'FAIL' }
    $color = if ($Ok) { 'Green' } else { 'Red' }
    Write-Host ("  [{0}] {1,-16} {2}" -f $mark, $Name, $Detail) -ForegroundColor $color
    if (-not $Ok) { $script:failures.Add($Name) }
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

Write-Host '== Cangjie on Windows — verify ==' -ForegroundColor Cyan
Write-Host ("  host      : {0} / {1}" -f [System.Environment]::OSVersion.VersionString, $env:PROCESSOR_ARCHITECTURE)
Write-Host ("  SDK home  : {0}" -f $SdkHome)
Write-Host ''

# 1. SDK layout
$bin       = Join-Path $SdkHome 'bin'
$toolsBin  = Join-Path $SdkHome 'tools\bin'
$cjc       = Join-Path $bin 'cjc.exe'
$cjpm      = Join-Path $toolsBin 'cjpm.exe'
$cjfmt     = Join-Path $toolsBin 'cjfmt.exe'
$cjlint    = Join-Path $toolsBin 'cjlint.exe'
$lsp       = Join-Path $toolsBin 'LSPServer.exe'
$runtimeLd = Join-Path $SdkHome 'runtime\lib\windows_x86_64_cjnative'

Write-Host '1) SDK layout'
Write-Check 'cjc.exe'       (Test-Path $cjc)       $cjc
Write-Check 'cjpm.exe'      (Test-Path $cjpm)      $cjpm
Write-Check 'cjfmt.exe'     (Test-Path $cjfmt)     $cjfmt
Write-Check 'cjlint.exe'    (Test-Path $cjlint)    $cjlint
Write-Check 'LSPServer.exe' (Test-Path $lsp)       $lsp
Write-Check 'runtime lib'   (Test-Path $runtimeLd) $runtimeLd

if (-not (Test-Path $cjc)) {
    Write-Host ''
    Write-Host 'SDK를 찾지 못했습니다. 공식 SDK 압축 해제 위치를 -SdkHome 으로 지정하세요.' -ForegroundColor Yellow
    Write-Host '  https://cangjie-lang.cn/download' -ForegroundColor Yellow
    exit 2
}

# 2. env
$env:CANGJIE_HOME = $SdkHome
$env:PATH = (@($bin, $toolsBin, $runtimeLd, (Join-Path $SdkHome 'tools\lib')) -join ';') + ';' + $env:PATH

Write-Host ''
Write-Host '2) Toolchain versions'
$cjcVersion = (& $cjc --version 2>&1 | Out-String).Trim()
$cjpmVersion = (& $cjpm --version 2>&1 | Out-String).Trim()
Write-Host ("  {0}" -f ($cjcVersion -replace "`r?`n", ' / '))
Write-Host ("  {0}" -f ($cjpmVersion -replace "`r?`n", ' / '))
Write-Check 'cjc version'  ($cjcVersion -match 'Cangjie Compiler')  ($cjcVersion.Split("`n")[0])
Write-Check 'cjpm version' ($cjpmVersion -match 'Cangjie Project')  $cjpmVersion

# 3. compile + run smoke
Write-Host ''
Write-Host '3) Compile & run smoke (cjc)'
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("cj-verify-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
    $src = Join-Path $tmp 'hello.cj'
    $outExe = Join-Path $tmp 'hello.exe'
    Write-Utf8NoBom $src "main() {`n    println(`"cangjie-windows-ok`")`n}`n"
    & $cjc $src -o $outExe | Out-Null
    $output = if (Test-Path $outExe) { (& $outExe | Out-String).Trim() } else { '' }
    Write-Check 'cjc compile' (Test-Path $outExe)
    Write-Check 'runtime exec' ($output -match 'cangjie-windows-ok') $output
}
finally {
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}

# 4. cjpm project flow
Write-Host ''
Write-Host '4) cjpm init / build'
$proj = Join-Path ([System.IO.Path]::GetTempPath()) ("cj-proj-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $proj | Out-Null
Push-Location $proj
try {
    $initOut = (& $cjpm init --name verify_proj 2>&1 | Out-String).Trim()
    Write-Check 'cjpm init' ($initOut -match 'success') ($initOut -split "`r?`n" | Select-Object -Last 1)
    $buildOut = (& $cjpm build 2>&1 | Out-String).Trim()
    Write-Check 'cjpm build' ($buildOut -match 'success') ($buildOut -split "`r?`n" | Select-Object -Last 1)
}
finally {
    Pop-Location
    Remove-Item -Recurse -Force $proj -ErrorAction SilentlyContinue
}

# 5. LSP stdio initialize
Write-Host ''
Write-Host '5) LSPServer stdio initialize'
if (Test-Path $lsp) {
    $proc = $null
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $lsp
        $psi.WorkingDirectory = $SdkHome
        $psi.UseShellExecute = $false
        $psi.RedirectStandardInput = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.CreateNoWindow = $true
        $psi.EnvironmentVariables['CANGJIE_HOME'] = $SdkHome

        $proc = [System.Diagnostics.Process]::Start($psi)
        $body = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"processId":null,"rootUri":null,"capabilities":{}}}'
        $proc.StandardInput.Write("Content-Length: $($body.Length)`r`n`r`n$body")
        $proc.StandardInput.Flush()

        $readTask = $proc.StandardOutput.ReadLineAsync()
        $gotReply = $readTask.Wait(15000)
        $firstLine = if ($gotReply) { $readTask.Result } else { '' }
        Write-Check 'LSP initialize' ($gotReply -and $firstLine -match 'Content-Length') $firstLine
    }
    catch {
        Write-Check 'LSP initialize' $false $_.Exception.Message
    }
    finally {
        if ($proc -and -not $proc.HasExited) { $proc.Kill() }
    }
}

Write-Host ''
if ($failures.Count -eq 0) {
    Write-Host 'RESULT: PASS — 창제 인프라를 이 PC에서 사용할 수 있습니다.' -ForegroundColor Green
    exit 0
}
Write-Host ('RESULT: {0} check(s) failed -> {1}' -f $failures.Count, ($failures -join ', ')) -ForegroundColor Red
exit 1
