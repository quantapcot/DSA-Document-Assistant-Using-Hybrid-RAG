Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-DockerOnlySetting {
    param([string] $Name, [string] $Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return $true }
    if ($Name -like '*_DATABASE_URL') {
        return $Value -match '@postgres(?::\d+)?(?:/|$)'
    }
    if ($Name -eq 'AUTH_SMTP_HOST') { return $Value.Trim() -ieq 'mailpit' }
    if ($Name -eq 'QDRANT_URL') { return $Value -match '^https?://qdrant(?::\d+)?(?:/|$)' }
    if ($Name -eq 'ENV') { return $Value.Trim() -ieq 'docker-local' }
    return $false
}

function Assert-NativeDatabaseUrls {
    param([string[]] $Names, [string] $ProfileHint = '')
    foreach ($name in $Names) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if (![string]::IsNullOrWhiteSpace($value) -and (Test-DockerOnlySetting $name $value)) {
            $hint = if ($ProfileHint) { " Update $ProfileHint or override $name in the current shell." } else { '' }
            throw "$name points to Docker-internal host 'postgres:5432'. Windows host processes must use loopback host port '127.0.0.1:55432'.$hint"
        }
    }
}

function Import-LocalCredentials {
    param([string] $Path, [string[]] $PreferProfile = @())
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    try {
        $settings = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw 'Cannot read the local credentials JSON.'
    }
    if ($settings -isnot [pscustomobject]) { throw 'Expected a local credentials object.' }
    $allowed = @(
        'PRACTICE_LOCAL_PYTHON', 'PRACTICE_LOCAL_GUEST_ADMIN_KEY', 'PRACTICE_LOCAL_WORKER_KEY',
        'PRACTICE_LOCAL_KNOWN_HOSTS', 'PRACTICE_JUDGE0_AUTH_TOKEN', 'PRACTICE_JUDGE0_DELETE_TOKEN',
        'PRACTICE_API_DATABASE_URL', 'PRACTICE_EXECUTION_API_DATABASE_URL',
        'PRACTICE_EXECUTION_WORKER_DATABASE_URL', 'PRACTICE_EXECUTION_WORKER_ROLE',
        'AUTH_DATABASE_URL', 'AUTH_SECRET_KEY', 'AUTH_EMAIL_OUTBOX_KEY', 'AUTH_APP_URL',
        'AUTH_CORS_ORIGINS', 'AUTH_COOKIE_SECURE', 'AUTH_COOKIE_SAMESITE', 'AUTH_JWT_ISSUER',
        'AUTH_JWT_AUDIENCE', 'AUTH_SMTP_HOST', 'AUTH_SMTP_PORT', 'AUTH_SMTP_MODE', 'AUTH_SMTP_FROM',
        'AUTH_SMTP_USERNAME', 'AUTH_SMTP_PASSWORD', 'SESSION_RUNTIME_DIR', 'QDRANT_MODE', 'QDRANT_URL',
        'TUTOR_RAG_ENABLED', 'ENV'
    )
    foreach ($setting in $settings.PSObject.Properties) {
        if ($setting.Name -cnotin $allowed -or $setting.Value -isnot [string]) {
            throw 'The local credentials file contains an unsupported setting.'
        }
    }
    foreach ($setting in $settings.PSObject.Properties) {
        $previous = [Environment]::GetEnvironmentVariable($setting.Name)
        $overrideDocker = ($null -ne $previous) -and (Test-DockerOnlySetting $setting.Name $previous)
        if ($null -eq $previous -or $overrideDocker -or $setting.Name -cin $PreferProfile) {
            [Environment]::SetEnvironmentVariable($setting.Name, $setting.Value)
            [pscustomobject]@{ Name = $setting.Name; PreviousValue = $previous }
        }
    }
}

function Invoke-VBoxChecked {
    param([string[]] $Arguments)
    $output = & $VBoxManage @Arguments
    if ($LASTEXITCODE -ne 0) { throw "VBoxManage failed at $($Arguments[0])." }
    $output
}

function Get-LocalVm {
    $config = @{}
    foreach ($line in (Invoke-VBoxChecked @('showvminfo', $VmName, '--machinereadable'))) {
        if ($line -match '^([^=]+)="(.*)"$') { $config[$Matches[1]] = $Matches[2] }
    }
    if ($config['name'] -cne $VmName -or !$config['UUID']) { throw 'VM identity could not be verified.' }
    $config
}

function Get-LocalState {
    if (Test-Path -LiteralPath $StateFile) {
        $saved = Get-Content -LiteralPath $StateFile -Raw | ConvertFrom-Json
        if ($saved.Worktree -cne $Worktree -or $saved.Vm -cne $VmName) {
            throw 'The state directory belongs to another worktree or VM.'
        }
        return $saved
    }
    return $null
}

function Save-LocalState {
    param($State)
    $tmp = "$StateFile.tmp"
    $State | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $tmp -Encoding utf8
    Move-Item -LiteralPath $tmp -Destination $StateFile -Force
}

function Get-OwnedProcess {
    param($Record)
    $process = Get-Process -Id $Record.Id -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -eq $Record.Start) {
        return $process
    }
    return $null
}

function Test-LocalTcp {
    param([string] $Address, [int] $Port)
    $client = [Net.Sockets.TcpClient]::new()
    try { return $client.ConnectAsync($Address, $Port).Wait(700) -and $client.Connected }
    catch { return $false }
    finally { $client.Dispose() }
}

function Assert-LocalTopology {
    param($Vm)
    if ($Vm['VMState'] -ne 'running' -or $Vm['nic1'] -ne 'hostonly' -or
        $Vm['hostonlyadapter1'] -ne $HostOnlyAdapter -or $Vm['cableconnected1'] -ne 'on') {
        throw 'Expected the dedicated host-only adapter with its cable connected.'
    }
    foreach ($number in 2..8) {
        if ($Vm["nic$number"] -ne 'none') { throw "Unexpected VM network adapter $number." }
    }
}

function Start-OwnedProcess {
    param([string] $Kind, [string] $Executable, [string[]] $Arguments, [string] $Directory)
    $line = ($Arguments | ForEach-Object {
        if ($_ -match '["\r\n]') { throw 'Unsupported character in process argument.' }
        '"' + $_ + '"'
    }) -join ' '
    $process = Start-Process -FilePath $Executable -ArgumentList $line -WorkingDirectory $Directory `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $StateDirectory "$Kind.out.log") `
        -RedirectStandardError (Join-Path $StateDirectory "$Kind.err.log")
    $State.Processes = @($State.Processes) + [pscustomobject]@{
        Kind = $Kind; Id = $process.Id; Start = $process.StartTime.ToUniversalTime().Ticks.ToString()
    }
    Save-LocalState $State
}

function Wait-LocalCondition {
    param([int] $Seconds, [scriptblock] $Check, [string] $Failure)
    $end = [Diagnostics.Stopwatch]::StartNew()
    while ($end.Elapsed.TotalSeconds -lt $Seconds) {
        if (& $Check) { return }
        Start-Sleep -Seconds 1
    }
    throw $Failure
}

function Invoke-WithPrivateEnvironment {
    param([string] $Exclude, [scriptblock] $Action)
    $held = @{}
    foreach ($item in (Get-ChildItem Env: | Where-Object {$_.Name -match $Exclude})) {
        $held[$item.Name] = $item.Value
        [Environment]::SetEnvironmentVariable($item.Name, $null)
    }
    try { & $Action }
    finally { foreach ($name in $held.Keys) { [Environment]::SetEnvironmentVariable($name, $held[$name]) } }
}

