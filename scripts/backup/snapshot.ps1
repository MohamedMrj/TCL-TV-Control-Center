# Read-only state snapshot used as the recovery baseline.
. "$PSScriptRoot\..\connection\common.ps1"
Connect-Tv
$out = "$script:Root\backups\state-$(Get-Date -Format yyyyMMdd-HHmmss)"; New-Item -ItemType Directory $out | Out-Null
$items = [ordered]@{
  'packages-all.txt'='pm list packages -f -U'; 'packages-disabled.txt'='pm list packages -d'; 'packages-user.txt'='pm list packages -3'
  'settings-global.txt'='settings list global'; 'settings-secure.txt'='settings list secure'; 'settings-system.txt'='settings list system'
  'default-home.txt'='cmd package resolve-activity -a android.intent.action.MAIN -c android.intent.category.HOME'
  'getprop.txt'='getprop'; 'wifi.txt'='dumpsys wifi'; 'private-dns.txt'='settings get global private_dns_mode; settings get global private_dns_specifier'
}
foreach($k in $items.Keys){ Invoke-Tv $items[$k] 120 | Out-File "$out\$k" -Encoding utf8 }
@"
BACKUP SCOPE - $(Get-Date -Format o) - serial $($script:Cfg.serial)
Captured (state records only): package list + enabled/disabled state, global/secure/system settings, default HOME activity, build props, Wi-Fi/DNS dump.
NOT captured (blocked without root): app data, login sessions, system partitions, Wi-Fi passwords, DRM keys.
Restore covers only changes journaled in data/history/changes.jsonl via scripts/recovery/restore.ps1.
"@ | Set-Content "$out\README.txt"
$out
