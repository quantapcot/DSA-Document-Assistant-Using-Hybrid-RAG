Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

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

