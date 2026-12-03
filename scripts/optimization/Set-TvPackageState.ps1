# Reversible, journaled package disable/enable. Uses `pm disable-user` only (never uninstall / clear data).
# Refuses protected packages. Project policy requires explicit user approval for disabling system packages:
# pass -Approved only when that approval exists.
param([Parameter(Mandatory)][string]$Package,[ValidateSet('disable','enable')][string]$Action='disable',[string]$Reason='',[ValidateSet('low','medium','high')][string]$Risk='medium',[switch]$Approved)
. "$PSScriptRoot\..\connection\common.ps1"
if ($Package -notmatch '^[a-zA-Z]\w*(\.\w+)+$') { throw "Invalid package name" }
$protected = '^(android$|com\.android\.(systemui|settings|providers\.|vending|shell)|com\.google\.android\.(gms|gsf|tvlauncher|apps\.tv\.launcherx|katniss|play|webview)|com\.tcl\.tvinput|com\.tcl\.tv|com\.realtek|vendor\.)'
if ($Package -match $protected) { throw "$Package is on the protected list (Category A/B). Not modified." }
if (-not $Approved) { throw "Explicit user approval required (-Approved)." }
Connect-Tv
$was = (Invoke-Tv "pm list packages -d") -split "`n" | Where-Object { $_.Trim() -eq "package:$Package" }
$cmd = if($Action -eq 'disable'){"pm disable-user --user 0 $Package"}else{"pm enable $Package"}
$rb  = if($Action -eq 'disable'){"pm enable $Package"}else{"pm disable-user --user 0 $Package"}
$id = Write-Change -Type pkg-disable -Target $Package -Original $(if($was){'disabled'}else{'enabled'}) -New $Action -Command $cmd -Rollback $rb -Reason $Reason -Risk $Risk
Invoke-Tv $cmd
"journaled change $id"
