# Read-only audit. Verifies identity first, then dumps raw outputs to data/snapshots/<timestamp>/.
$root = Resolve-Path "$PSScriptRoot\..\.."
$adb  = "$root\tools\platform-tools\adb.exe"
$cfg  = Get-Content "$root\config\device.local.json" | ConvertFrom-Json
$t    = $cfg.address
$ser  = (& $adb -s $t shell getprop ro.serialno).Trim()
if ($ser -ne $cfg.serial) { throw "Identity mismatch: got '$ser', expected '$($cfg.serial)'. Aborting." }
$out = "$root\data\snapshots\audit-$(Get-Date -Format yyyyMMdd-HHmmss)"; New-Item -ItemType Directory $out | Out-Null
$cmds = [ordered]@{
 getprop='getprop'; cpuinfo='cat /proc/cpuinfo'; meminfo='cat /proc/meminfo'; version='cat /proc/version'
 df='df -h'; uptime='uptime'; top='top -b -n 1 -m 25'; thermal='dumpsys thermalservice'
 dumpsys_meminfo='dumpsys meminfo'; zram='cat /proc/swaps'; display='dumpsys display'
 media_codecs='dumpsys media.codec'; wifi='dumpsys wifi'; connectivity='dumpsys connectivity'
 pkg_all='pm list packages -f -U'; pkg_disabled='pm list packages -d'; pkg_user='pm list packages -3'; pkg_system='pm list packages -s'
 webview='dumpsys webviewupdate'; launcher='cmd package resolve-activity -a android.intent.action.MAIN -c android.intent.category.HOME'
 settings_global='settings list global'; settings_secure='settings list secure'; settings_system='settings list system'
 jobs='dumpsys jobscheduler'; activity='dumpsys activity processes'; sf='dumpsys SurfaceFlinger'
 ps='ps -A'; features='pm list features'; crashes='dumpsys dropbox --print'
}
foreach($k in $cmds.Keys){ try{ & $adb -s $t shell $cmds[$k] 2>&1 | Out-File "$out\$k.txt" -Encoding utf8 }catch{ "ERR $_" | Out-File "$out\$k.txt" } }
"$out"
