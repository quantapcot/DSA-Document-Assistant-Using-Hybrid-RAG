[CmdletBinding()]
param(
    [string] $VmName = 'dsa-judge0-ubuntu22',
    [string] $VBoxManage = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe',
    [string] $HostOnlyAdapter = 'VirtualBox Host-Only Ethernet Adapter',
    [string] $GuestAddress = '192.168.56.247',
    [string] $StateDirectory = (Join-Path $env:LOCALAPPDATA 'DSA\state65-local'),
    [string] $Python = 'python.exe',
    [int] $GuestAdminPort = 12222,
    [int] $TunnelPort = 12358,
    [int] $ApiPort = 8000,
    [int] $WebPort = 5173,
    [switch] $JudgeOnly,
    [switch] $AdoptRunningVm
)

$Worktree = $PSScriptRoot
$StateDirectory = [IO.Path]::GetFullPath($StateDirectory)
$StateFile = Join-Path $StateDirectory 'state.json'
. (Join-Path $Worktree 'scripts/state65/local-common.ps1')
$helper = Join-Path $Worktree 'scripts/state65/local-service.py'
$backend = Join-Path $Worktree 'backend'
$web = Join-Path $Worktree 'frontend/web'
$pythonPath = (Get-Command $Python -ErrorAction Stop).Source
$ssh = (Get-Command ssh.exe -ErrorAction Stop).Source
$env:PYTHONPATH = $backend + [IO.Path]::PathSeparator + $env:PYTHONPATH
$env:PRACTICE_JUDGE0_URL = "http://127.0.0.1:$TunnelPort"

$required = @('PRACTICE_LOCAL_GUEST_ADMIN_KEY', 'PRACTICE_LOCAL_WORKER_KEY', 'PRACTICE_LOCAL_KNOWN_HOSTS',
              'PRACTICE_JUDGE0_AUTH_TOKEN', 'PRACTICE_JUDGE0_DELETE_TOKEN')
if (!$JudgeOnly) {
    $required += @('AUTH_DATABASE_URL', 'PRACTICE_API_DATABASE_URL', 'PRACTICE_EXECUTION_API_DATABASE_URL',
                   'PRACTICE_EXECUTION_WORKER_DATABASE_URL', 'PRACTICE_EXECUTION_WORKER_ROLE')
    if (!(Test-Path -LiteralPath (Join-Path $web 'node_modules/vite/bin/vite.js'))) {
        throw 'Install the frontend dependencies in this worktree first.'
    }
}
foreach ($name in $required) {
    if ([string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($name))) { throw "Missing $name." }
}
foreach ($value in @($env:PRACTICE_LOCAL_GUEST_ADMIN_KEY, $env:PRACTICE_LOCAL_WORKER_KEY, $env:PRACTICE_LOCAL_KNOWN_HOSTS)) {
    if (!(Test-Path -LiteralPath $value -PathType Leaf)) { throw 'SSH key or pinned known_hosts file is missing.' }
}
$sshOptions = @('-o','BatchMode=yes','-o','ConnectTimeout=4','-o','IdentitiesOnly=yes',
                '-o','StrictHostKeyChecking=yes','-o','GlobalKnownHostsFile=none',
                '-o',"UserKnownHostsFile=$env:PRACTICE_LOCAL_KNOWN_HOSTS")
$adminOptions = $sshOptions + @('-i',$env:PRACTICE_LOCAL_GUEST_ADMIN_KEY,'-p',"$GuestAdminPort",'judgeadmin@127.0.0.1')

New-Item -ItemType Directory -Path $StateDirectory -Force | Out-Null
$lock = [IO.File]::Open((Join-Path $StateDirectory 'operation.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
    $vm = Get-LocalVm
    $State = Get-LocalState
    if (!$State) {
        if ($vm['nic1'] -ne 'nat' -or ($vm['VMState'] -ne 'poweroff' -and
            !($AdoptRunningVm -and $vm['VMState'] -eq 'running'))) {
            throw 'Start with the dedicated VM powered off and its management adapter set to NAT.'
        }
        $State = [pscustomobject]@{ Worktree=$Worktree; Vm=$VmName; UUID=$vm['UUID']; Processes=@();
                                    TunnelPort=$TunnelPort; ApiPort=$ApiPort; WebPort=$WebPort }
        Save-LocalState $State
    }
    if ($State.UUID -ne $vm['UUID'] -or $State.TunnelPort -ne $TunnelPort -or
        $State.ApiPort -ne $ApiPort -or $State.WebPort -ne $WebPort) {
        throw 'Use the original VM and ports from this state directory.'
    }
    foreach ($number in 2..8) {
        if ($vm["nic$number"] -ne 'none') { throw "Unexpected VM network adapter $number." }
    }
    if ($vm['VMState'] -eq 'poweroff') {
        if ($vm['nic1'] -ne 'nat') { throw 'Management NAT must be restored before boot.' }
        Invoke-VBoxChecked @('startvm', $State.UUID, '--type', 'headless') | Out-Null
        $vm = Get-LocalVm
    }
    if ($vm['VMState'] -ne 'running') { throw 'Expected a running VM.' }
    if ($vm['nic1'] -eq 'nat') {
        Wait-LocalCondition 75 {
            $null = & $ssh @adminOptions 'systemctl is-active --quiet ssh && systemctl is-active --quiet docker && test -d /sys/fs/cgroup/memory && test -d /sys/fs/cgroup/pids && test -d /sys/fs/cgroup/cpu,cpuacct' 2>$null
            $LASTEXITCODE -eq 0
        } 'Guest SSH, Docker or cgroup v1 did not become available. Check the console.'
        $null = & $ssh @adminOptions 'test -f /run/dsa-judge0-local.ready' 2>$null
        if ($LASTEXITCODE -ne 0) {
            Write-Output 'In the guest console run the sudo systemd-run command in docs/STATE_6_5_LOCAL_RUNBOOK.md.'
            Write-Output 'Run this script again when the guest runner is waiting for the adapter switch.'
            exit 2
        }
        Invoke-VBoxChecked @('controlvm', $State.UUID, 'setlinkstate1', 'off') | Out-Null
        Invoke-VBoxChecked @('controlvm', $State.UUID, 'nic1', 'hostonly', $HostOnlyAdapter) | Out-Null
        Invoke-VBoxChecked @('controlvm', $State.UUID, 'setlinkstate1', 'off') | Out-Null
        Start-Sleep -Seconds 4
        Invoke-VBoxChecked @('controlvm', $State.UUID, 'setlinkstate1', 'on') | Out-Null
    }
    Assert-LocalTopology (Get-LocalVm)
    if ((Test-LocalTcp $GuestAddress 22) -or (Test-LocalTcp $GuestAddress 2358)) {
        throw 'Direct host-only access to management SSH or Judge0 is open.'
    }

    function Start-LocalRole {
        param([string] $Kind, [int] $Port, [string] $Executable, [string[]] $Arguments, [string] $Directory)
        $records = @($State.Processes | Where-Object {$_.Kind -eq $Kind})
        foreach ($item in $records) { if (Get-OwnedProcess $item) {return} }
        if ($Port -gt 0 -and (Test-LocalTcp '127.0.0.1' $Port)) {
            throw "Loopback port $Port is owned by another process."
        }
        $State.Processes = @($State.Processes | Where-Object {$_.Kind -ne $Kind})
        Start-OwnedProcess $Kind $Executable $Arguments $Directory
    }

    Wait-LocalCondition 90 { Test-LocalTcp $GuestAddress 2222 } 'Guest Worker SSH listener is unavailable. Inspect the guest unit and rerun this script without changing topology.'
    Start-LocalRole 'tunnel' $TunnelPort $ssh ($sshOptions + @('-NT','-o','ExitOnForwardFailure=yes',
        '-o','ServerAliveInterval=10','-o','ServerAliveCountMax=2','-o',"HostKeyAlias=[127.0.0.1]:$GuestAdminPort",
        '-i',$env:PRACTICE_LOCAL_WORKER_KEY,'-p','2222','-L',"127.0.0.1:${TunnelPort}:127.0.0.1:2358","judgeadmin@$GuestAddress")) $Worktree
    Wait-LocalCondition 65 {
        $null = & $pythonPath $helper 'probe-judge' "$TunnelPort" 2>$null
        $LASTEXITCODE -eq 0
    } 'Judge0 failed its authenticated runtime and isolation checks.'

    if ($JudgeOnly) {
        Write-Output "Judge0 ready through host-only SSH on 127.0.0.1:$TunnelPort."
        return
    }

    $apiStop = Join-Path $StateDirectory 'api.stop'
    $workerStop = Join-Path $StateDirectory 'worker.stop'
    if ((Test-Path $apiStop) -or (Test-Path $workerStop)) { throw 'Finish stop-local.ps1 before restarting services.' }
    $env:PRACTICE_EXECUTION_ENABLED = 'true'
    Invoke-WithPrivateEnvironment '^(AUTH_|GROQ_|PRACTICE_EXECUTION_API_DATABASE_URL$|PRACTICE_API_DATABASE_URL$)' {
        Start-LocalRole 'worker' 0 $pythonPath @($helper,'worker',$workerStop,'0') $backend
    }

    # Backend and browser must not inherit provider credentials or the worker DSN.
    $held = @{}
    foreach ($name in @('PRACTICE_JUDGE0_AUTH_TOKEN','PRACTICE_JUDGE0_DELETE_TOKEN','PRACTICE_EXECUTION_WORKER_DATABASE_URL')) {
        $held[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, $null)
    }
    try {
        Start-LocalRole 'api' $ApiPort $pythonPath @($helper,'api',$apiStop,"$ApiPort") $backend
        $env:E2E_BACKEND_URL = "http://127.0.0.1:$ApiPort"
        $env:VITE_API_BASE_URL = '/'
        $env:VITE_USE_MOCK_API = 'false'
        $node = (Get-Command node.exe -ErrorAction Stop).Source
        Invoke-WithPrivateEnvironment '^(AUTH_|GROQ_|PRACTICE_)' {
            Start-LocalRole 'web' $WebPort $node @('node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',"$WebPort",'--strictPort') $web
        }
    } finally {
        foreach ($name in $held.Keys) { [Environment]::SetEnvironmentVariable($name, $held[$name]) }
    }
    Wait-LocalCondition 90 {
        $null = & $pythonPath $helper 'probe-api' "$ApiPort" 2>$null
        $LASTEXITCODE -eq 0 -and (Test-LocalTcp '127.0.0.1' $WebPort)
    } 'Backend or Worker readiness did not pass. Use stop-local.ps1 to clean up owned services.'
    Write-Output "Workspace ready at http://127.0.0.1:$WebPort."
} finally { $lock.Dispose() }

