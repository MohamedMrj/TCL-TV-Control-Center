# Standalone recovery. Needs only adb + this repo; independent of any dashboard/launcher.
#   .\restore.ps1             -> list pending changes
#   .\restore.ps1 -All        -> roll back every un-reverted change (newest first)
#   .\restore.ps1 -Id abc123  -> roll back one change
param([switch]$All,[string]$Id)
. "$PSScriptRoot\..\connection\common.ps1"
$f = "$script:Root\data\history\changes.jsonl"
if (-not (Test-Path $f)) { "No changes journaled - nothing to restore."; return }
$entries = @(Get-Content $f | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json })
$pending = @($entries | Where-Object { -not $_.rolled_back })
if (-not $All -and -not $Id) { $pending | Select-Object id,ts,type,target,original,new,risk | Format-Table -AutoSize; return }
Connect-Tv
$sel = if($All){ $pending | Sort-Object ts -Descending } else { $pending | Where-Object id -eq $Id }
if (-not $sel) { "No matching pending change."; return }
$ok = '^(pm (enable|disable-user --user 0) \w+(\.\w+)+|settings put (global|secure|system) [\w.]+ \S+|settings delete (global|secure|system) [\w.]+)$'
foreach($c in $sel){
  if ($c.rollback -notmatch $ok) { Write-Warning "Skipping $($c.id): rollback command failed validation"; continue }
  "Rolling back $($c.id): $($c.rollback)"
  Invoke-Tv $c.rollback | Out-Host
  $c.rolled_back = $true
}
$entries | ForEach-Object { $_ | ConvertTo-Json -Compress } | Set-Content $f -Encoding utf8
"Done. Verify the TV manually (home, settings, remote, Wi-Fi)."
