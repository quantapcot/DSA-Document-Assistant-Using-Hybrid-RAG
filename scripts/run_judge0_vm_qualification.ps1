<#
.SYNOPSIS
  Autonomous Judge0 Live Qualification Runner (Phase F Handover).
  Execute on the Windows/Linux host where VirtualBox VM `dsa-judge0-ubuntu22` is provisioned.
  Produces a standardized `judge0_qualification_package.json` for automated ingestion.
#>
param(
    [string]$OutputDir = "artifacts\judge0_qualification",
    [string]$PythonExe = ".\.venv\Scripts\python.exe",
    [switch]$SkipE2E
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$gitSha = (git rev-parse HEAD).Trim()
$branch = (git rev-parse --abbrev-ref HEAD).Trim()
$startedAt = (Get-Date).ToUniversalTime().ToString("o")

Write-Host "[Judge0 Qualification] Branch=$branch SHA=$gitSha Output=$OutputDir"

# 1. Preflight (8-stage transport & config check)
$preflightPath = Join-Path $OutputDir "preflight.json"
& $PythonExe scripts\verify_execution_preflight.py --json | Out-File -Encoding utf8 $preflightPath
$preflightExit = $LASTEXITCODE
$preflightObj = Get-Content -Raw $preflightPath | ConvertFrom-Json

if (-not $preflightObj.preflight_transport_ready) {
    Write-Warning "Preflight transport not ready (exit=$preflightExit). Recording BLOCKED package."
    $pkg = [ordered]@{
        schema_version = "judge0_qualification_package_v1"
        status = "BLOCKED"
        git_sha = $gitSha
        branch = $branch
        started_at_utc = $startedAt
        finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
        preflight = $preflightObj
        live_pytest_exit = $null
        live_e2e_exit = $null
        mock_verdicts_used = $false
    }
    $pkg | ConvertTo-Json -Depth 10 | Out-File -Encoding utf8 (Join-Path $OutputDir "judge0_qualification_package.json")
    exit 2
}

# 2. Run 6 live Judge0 tests (Python 3, C++17, sandbox isolation, verified verdict, cleanup)
$pytestLog = Join-Path $OutputDir "live_pytest.log"
$env:RUN_LIVE_EXECUTION_TESTS = "1"
& $PythonExe -m pytest tests/auth/test_execution_api_integration.py tests/auth/test_execution_worker_integration.py -k "live" -v --tb=short *>&1 | Tee-Object -FilePath $pytestLog
$pytestExit = $LASTEXITCODE

# 3. Run real Judge0 Playwright E2E (unless skipped)
$e2eExit = $null
$e2eLog = Join-Path $OutputDir "live_e2e.log"
if (-not $SkipE2E) {
    Push-Location frontend\web
    try {
        $env:E2E_REAL_STACK = "1"
        $env:E2E_LIVE_JUDGE0 = "1"
        npx playwright test e2e/workspace-execution.real.spec.ts --project=real-chromium *>&1 | Tee-Object -FilePath (Join-Path "..\.." $e2eLog)
        $e2eExit = $LASTEXITCODE
    } finally {
        Pop-Location
    }
}

$overallStatus = if ($pytestExit -eq 0 -and ($SkipE2E -or $e2eExit -eq 0)) { "PASS" } else { "FAIL" }
$pkg = [ordered]@{
    schema_version = "judge0_qualification_package_v1"
    status = $overallStatus
    git_sha = $gitSha
    branch = $branch
    started_at_utc = $startedAt
    finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    preflight = $preflightObj
    live_pytest_exit = $pytestExit
    live_e2e_exit = $e2eExit
    e2e_skipped = [bool]$SkipE2E
    mock_verdicts_used = $false
}
$pkgPath = Join-Path $OutputDir "judge0_qualification_package.json"
$pkg | ConvertTo-Json -Depth 10 | Out-File -Encoding utf8 $pkgPath
Write-Host "[Judge0 Qualification] Completed status=$overallStatus -> $pkgPath"
if ($overallStatus -ne "PASS") { exit 1 }
