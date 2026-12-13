<#
.SYNOPSIS
  Autonomous Judge0 Live Qualification Runner (F20 Remediated).
  Execute on the host where VirtualBox VM `dsa-judge0-ubuntu22` is provisioned.
  Uses the ACTUAL 3 test modules (6 `test_live_*` cases) with `PRACTICE_TEST_JUDGE0=1`,
  exports JUnit XML + Playwright JSON report + SHA-256 manifest (UTF-8 no BOM).
#>
param(
    [string]$OutputDir = "artifacts\judge0_qualification",
    [string]$PythonExe = ".\.venv\Scripts\python.exe",
    [switch]$SkipE2E
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

function Write-Utf8NoBom([string]$Path, [string]$Text) {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Resolve-Path -LiteralPath (Split-Path -Parent $Path)).Path + "\" + (Split-Path -Leaf $Path), $Text, $utf8NoBom)
}

function Get-FileSha256([string]$Path) {
    if (-not (Test-Path $Path)) { return $null }
    return (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToLowerInvariant()
}

$gitSha = (git rev-parse HEAD).Trim()
$branch = (git rev-parse --abbrev-ref HEAD).Trim()
$startedAt = (Get-Date).ToUniversalTime().ToString("o")

$expectedTestFiles = @(
    "tests/auth/test_execution_api.py",
    "tests/auth/test_execution_worker.py",
    "tests/auth/test_judging_engine.py"
)
$expectedTestIds = @(
    "test_live_execution_http",
    "test_live_worker_python_cpp",
    "test_live_worker_reconciles_a_late_real_token",
    "test_live_worker_resumes_real_token",
    "test_live_judging_engine",
    "test_live_judging_recovers_multiple_cases"
)

# 1. Preflight (8-stage transport & config check)
$preflightPath = Join-Path $OutputDir "preflight.json"
$preflightRaw = & $PythonExe scripts\verify_execution_preflight.py --json
$preflightExit = $LASTEXITCODE
Write-Utf8NoBom $preflightPath ($preflightRaw -join "`n")
$preflightObj = $preflightRaw | ConvertFrom-Json

if (-not $preflightObj.preflight_transport_ready) {
    $pkg = [ordered]@{
        schema_version = "judge0_qualification_package_v2"
        status = "BLOCKED"
        git_sha = $gitSha
        branch = $branch
        started_at_utc = $startedAt
        finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
        preflight = $preflightObj
        expected_live_tests = $expectedTestIds
        junit_xml = $null
        e2e_report_json = $null
        artifact_sha256 = @{ "preflight.json" = (Get-FileSha256 $preflightPath) }
        mock_verdicts_used = $false
    }
    Write-Utf8NoBom (Join-Path $OutputDir "judge0_qualification_package.json") ($pkg | ConvertTo-Json -Depth 10)
    exit 2
}

# 2. Run ACTUAL 6 live Judge0 tests with real gate PRACTICE_TEST_JUDGE0=1 and JUnit XML output
$junitPath = Join-Path $OutputDir "live_pytest_junit.xml"
$pytestLogPath = Join-Path $OutputDir "live_pytest.log"
$env:PRACTICE_TEST_JUDGE0 = "1"
& $PythonExe -m pytest $expectedTestFiles -k "test_live_" -v --tb=short "--junitxml=$junitPath" *>&1 | Tee-Object -FilePath $pytestLogPath
$pytestExit = $LASTEXITCODE

# 3. Run real Judge0 Playwright E2E with machine-readable JSON output
$e2eExit = $null
$e2eJsonPath = Join-Path $OutputDir "live_e2e_report.json"
if (-not $SkipE2E) {
    Push-Location frontend\web
    try {
        $env:E2E_REAL_STACK = "1"
        $env:E2E_LIVE_JUDGE0 = "1"
        $env:PLAYWRIGHT_JSON_OUTPUT_NAME = (Resolve-Path -LiteralPath "..\..").Path + "\" + $e2eJsonPath
        npx playwright test e2e/workspace-execution.real.spec.ts --project=real-chromium --reporter=json
        $e2eExit = $LASTEXITCODE
    } finally {
        Pop-Location
    }
}

$overallStatus = if ($pytestExit -eq 0 -and (-not $SkipE2E) -and $e2eExit -eq 0) { "PASS" } else { "FAIL" }
$hashes = [ordered]@{
    "preflight.json" = (Get-FileSha256 $preflightPath)
    "live_pytest_junit.xml" = (Get-FileSha256 $junitPath)
    "live_pytest.log" = (Get-FileSha256 $pytestLogPath)
    "live_e2e_report.json" = (Get-FileSha256 $e2eJsonPath)
}

$pkg = [ordered]@{
    schema_version = "judge0_qualification_package_v2"
    status = $overallStatus
    git_sha = $gitSha
    branch = $branch
    started_at_utc = $startedAt
    finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    preflight = $preflightObj
    expected_live_tests = $expectedTestIds
    junit_xml = "live_pytest_junit.xml"
    pytest_log = "live_pytest.log"
    e2e_report_json = if ($SkipE2E) { $null } else { "live_e2e_report.json" }
    live_pytest_exit = $pytestExit
    live_e2e_exit = $e2eExit
    e2e_skipped = [bool]$SkipE2E
    artifact_sha256 = $hashes
    mock_verdicts_used = $false
}
Write-Utf8NoBom (Join-Path $OutputDir "judge0_qualification_package.json") ($pkg | ConvertTo-Json -Depth 10)
if ($overallStatus -ne "PASS") { exit 1 }
