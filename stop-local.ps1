[CmdletBinding()]
param(
    [string] $VmName = 'dsa-judge0-ubuntu22',
    [string] $VBoxManage = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe',
    [string] $StateDirectory = (Join-Path $env:LOCALAPPDATA 'DSA\state65-local')
)

$Worktree = $PSScriptRoot
$StateDirectory = [IO.Path]::GetFullPath($StateDirectory)
$StateFile = Join-Path $StateDirectory 'state.json'
. (Join-Path $Worktree 'scripts/state65/local-common.ps1')
if (!(Test-Path -LiteralPath $StateFile)) { Write-Output 'No local session owned by this state directory.'; return }

$lock = [IO.File]::Open((Join-Path $StateDirectory 'operation.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
    $State = Get-LocalState
    if (!$State) { return }
    $vm = Get-LocalVm
    if ($vm['UUID'] -ne $State.UUID) { throw 'VM identity no longer matches the owned session.' }

    foreach ($kind in @('web','api','worker','tunnel')) {
        foreach ($item in @($State.Processes | Where-Object {$_.Kind -eq $kind})) {
            $process = Get-OwnedProcess $item
            if (!$process) { continue }
            if ($kind -in @('api','worker')) {
                New-Item -ItemType File -Path (Join-Path $StateDirectory "$kind.stop") -Force | Out-Null
            } else {
                Stop-Process -InputObject $process -ErrorAction Stop
            }
            if (!$process.WaitForExit(45000)) { throw "$kind did not stop safely. VM left running for recovery." }
        }
        $State.Processes = @($State.Processes | Where-Object {$_.Kind -ne $kind})
        Save-LocalState $State
    }
    if ($vm['VMState'] -eq 'running') {
        Invoke-VBoxChecked @('controlvm', $State.UUID, 'acpipowerbutton') | Out-Null
        Wait-LocalCondition 60 { (Get-LocalVm)['VMState'] -eq 'poweroff' } 'ACPI did not finish. Check the guest console.'
    } elseif ($vm['VMState'] -ne 'poweroff') {
        throw 'Guest is neither running nor powered off. Check the console.'
    }
    $vm = Get-LocalVm
    if ($vm['nic1'] -eq 'hostonly') {
        Invoke-VBoxChecked @('modifyvm', $State.UUID, '--nic1', 'nat', '--cableconnected1', 'on') | Out-Null
    } elseif ($vm['nic1'] -ne 'nat') {
        throw 'Unexpected adapter configuration. Inspect before restarting.'
    }
    $vm = Get-LocalVm
    if ($vm['nic1'] -ne 'nat' -or $vm['VMState'] -ne 'poweroff') { throw 'Unable to verify the final VM state.' }
    foreach ($path in @($StateFile, (Join-Path $StateDirectory 'api.stop'), (Join-Path $StateDirectory 'worker.stop'))) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    }
    Write-Output 'Owned services stopped. VM powered off with management NAT restored.'
} finally { $lock.Dispose() }

