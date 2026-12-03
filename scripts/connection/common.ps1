# Shared helpers. Dot-source: . "$PSScriptRoot\..\connection\common.ps1"
# Every device call goes through Invoke-Tv, which pins the serial and verifies identity once per session.
$script:Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$script:Adb  = "$script:Root\tools\platform-tools\adb.exe"
$script:Cfg  = Get-Content "$script:Root\config\device.local.json" -Raw | ConvertFrom-Json
$script:Verified = $false

function Connect-Tv {
    & $script:Adb connect $script:Cfg.address 2>&1 | Out-Null
    $state = (& $script:Adb -s $script:Cfg.address get-state 2>&1) -join ''
    if ($state -ne 'device') { throw "TV not ready (state: $state). Check that it is on, same Wi-Fi, and debugging authorized." }
    $ser = ((& $script:Adb -s $script:Cfg.address shell getprop ro.serialno) -join '').Trim()
    $mfr = ((& $script:Adb -s $script:Cfg.address shell getprop ro.product.manufacturer) -join '').Trim()
    if ($ser -ne $script:Cfg.serial -or $mfr -ne $script:Cfg.manufacturer) { throw "Identity mismatch (serial '$ser', maker '$mfr'). Refusing to continue." }
    $script:Verified = $true
}

# Runs one command on the verified TV with a timeout. The command string is executed by the device shell,
# so callers must only pass fixed/validated strings (never raw untrusted input).
function Invoke-Tv {
    param([Parameter(Mandatory)][string]$Command, [int]$TimeoutSec = 60)
    if (-not $script:Verified) { Connect-Tv }
    $j = Start-Job { param($a,$t,$c) & $a -s $t shell $c 2>&1 } -ArgumentList $script:Adb,$script:Cfg.address,$Command
    if (-not (Wait-Job $j -Timeout $TimeoutSec)) { Stop-Job $j; Remove-Job $j -Force; throw "Timeout after ${TimeoutSec}s: $Command" }
    $r = Receive-Job $j; Remove-Job $j; return ($r -join "`n")
}

# Append-only change journal. type: pkg-disable | setting. The rollback command is stored with the entry.
function Write-Change {
    param([string]$Type,[string]$Target,[string]$Original,[string]$New,[string]$Command,[string]$Rollback,[string]$Reason,[string]$Risk)
    $e = [ordered]@{ id=[guid]::NewGuid().ToString('N').Substring(0,8); ts=(Get-Date).ToString('o'); serial=$script:Cfg.serial
        type=$Type; target=$Target; original=$Original; new=$New; command=$Command; rollback=$Rollback; reason=$Reason; risk=$Risk; rolled_back=$false }
    $dir = "$script:Root\data\history"; New-Item -ItemType Directory -Force $dir | Out-Null
    ($e | ConvertTo-Json -Compress) | Add-Content "$dir\changes.jsonl" -Encoding utf8
    return $e.id
}
