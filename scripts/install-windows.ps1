<#
.SYNOPSIS
    cangjie-forge Cursor 확장을 Windows에서 빌드하고 설치합니다.

.DESCRIPTION
    1) extension/ 의존성 설치 -> 2) tsc 컴파일 -> 3) VSIX 패키징
    -> 4) Cursor(또는 VS Code)에 설치 -> 5) CANGJIE_HOME 환경변수 확인/등록.

.PARAMETER SdkHome
    CANGJIE_HOME 으로 등록할 SDK 루트. 기본값 C:\cangjie.

.PARAMETER PersistEnv
    CANGJIE_HOME 사용자 환경변수가 없을 때 영구 등록합니다(setx).

.PARAMETER SkipInstall
    VSIX 생성까지만 하고 에디터 설치 단계는 건너뜁니다.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\install-windows.ps1 -PersistEnv
#>
[CmdletBinding()]
param(
    [string]$SdkHome = $(if ($env:CANGJIE_HOME) { $env:CANGJIE_HOME } else { 'C:\cangjie' }),
    [switch]$PersistEnv,
    [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$extDir = Join-Path $repoRoot 'extension'

if (-not (Test-Path (Join-Path $extDir 'package.json'))) {
    throw "extension/package.json 을 찾을 수 없습니다: $extDir"
}

Write-Host '== cangjie-forge / Windows install ==' -ForegroundColor Cyan

# 0. SDK sanity
$cjc = Join-Path $SdkHome 'bin\cjc.exe'
if (Test-Path $cjc) {
    Write-Host ("  SDK: {0} -> {1}" -f $SdkHome, (& $cjc --version)) -ForegroundColor Green
}
else {
    Write-Warning "cjc.exe 를 $SdkHome 에서 찾지 못했습니다. 확장은 설치되지만 Doctor 에서 SDK NOT FOUND 로 표시됩니다."
}

# 1. node / npm
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npm) { throw 'npm 을 찾을 수 없습니다. Node.js LTS 설치 후 다시 실행하세요.' }
Write-Host ("  npm : {0}" -f (& npm --version))

# 2. deps + compile
Push-Location $extDir
try {
    if (Test-Path 'package-lock.json') {
        Write-Host '  [1/4] npm ci'
        & npm ci --no-audit --no-fund
    }
    else {
        Write-Host '  [1/4] npm install'
        & npm install --no-audit --no-fund
    }
    if ($LASTEXITCODE -ne 0) { throw 'npm install 실패' }

    Write-Host '  [2/4] npm run compile'
    & npm run compile
    if ($LASTEXITCODE -ne 0) { throw 'tsc 컴파일 실패 — 위 TypeScript 오류를 확인하세요.' }

    # 3. package
    Write-Host '  [3/4] vsce package'
    $dist = Join-Path $repoRoot 'dist'
    New-Item -ItemType Directory -Force -Path $dist | Out-Null
    $pkg = Get-Content 'package.json' -Raw | ConvertFrom-Json
    $vsix = Join-Path $dist ("{0}-{1}-windows.vsix" -f $pkg.name, $pkg.version)
    & npx --yes '@vscode/vsce' package --no-dependencies --allow-missing-repository --out $vsix
    if ($LASTEXITCODE -ne 0) {
        throw "vsce package 실패. 수동 설치: Cursor > F5 (extension/ 폴더에서 Launch Extension)"
    }
    Write-Host ("  VSIX: {0}" -f $vsix) -ForegroundColor Green

    # 4. install
    if ($SkipInstall) {
        Write-Host '  [4/4] skip (--SkipInstall)'
    }
    else {
        $cli = $null
        foreach ($candidate in @('cursor', 'code')) {
            $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
            if ($cmd) { $cli = $candidate; break }
        }
        if (-not $cli) {
            Write-Warning 'cursor/code CLI 를 찾지 못했습니다. VSIX 를 수동 설치하세요: Extensions > ... > Install from VSIX'
        }
        else {
            Write-Host ("  [4/4] {0} --install-extension" -f $cli)
            & $cli --install-extension $vsix --force
            if ($LASTEXITCODE -ne 0) { Write-Warning "$cli 설치 실패 — VSIX 수동 설치를 사용하세요." }
        }
    }
}
finally {
    Pop-Location
}

# 5. env
if (-not $env:CANGJIE_HOME) {
    if ($PersistEnv) {
        [System.Environment]::SetEnvironmentVariable('CANGJIE_HOME', $SdkHome, 'User')
        Write-Host ("  CANGJIE_HOME 등록(User): {0}" -f $SdkHome) -ForegroundColor Green
    }
    else {
        Write-Warning "CANGJIE_HOME 이 비어 있습니다. -PersistEnv 로 등록하거나 설정에서 cangjieCursor.sdkPath 를 지정하세요."
    }
}

Write-Host ''
Write-Host '다음 단계:' -ForegroundColor Cyan
Write-Host '  1) Cursor 재시작 후 *.cj 파일 열기'
Write-Host '  2) Command Palette > "Cangjie: Doctor" 로 SDK/LSP 표 확인'
Write-Host '  3) powershell -ExecutionPolicy Bypass -File scripts\verify-windows.ps1 로 툴체인 검증'
