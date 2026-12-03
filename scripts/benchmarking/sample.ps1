# Read-only performance sampler. Start it, then play the video on the TV; Ctrl+C or -DurationSec ends it.
#   pwsh sample.ps1 -Label baseline-tvbro-playback -DurationSec 120 -IntervalSec 5
# Output: data/benchmarks/<label>-<timestamp>.csv (+ .meta.json). Missing values are left empty, never invented.
param([Parameter(Mandatory)][ValidatePattern('^[\w-]+$')][string]$Label,[int]$DurationSec=120,[ValidateRange(2,60)][int]$IntervalSec=5,[string]$Notes='')
. "$PSScriptRoot\..\connection\common.ps1"
Connect-Tv
$stamp = Get-Date -Format yyyyMMdd-HHmmss
$csv = "$script:Root\data\benchmarks\$Label-$stamp.csv"
New-Item -ItemType Directory -Force "$script:Root\data\benchmarks" | Out-Null
# One device-side command per sample keeps load on the TV small.
$probe = 'grep -E "^(MemAvailable|MemFree|SwapTotal|SwapFree):" /proc/meminfo; grep -E "^(pswpin|pswpout|pgmajfault|allocstall_normal|allocstall_movable) " /proc/vmstat; cat /proc/loadavg; top -b -n 1 -m 12 2>/dev/null | sed -n "4p;7,14p"; dumpsys activity activities | grep -m1 mResumedActivity'
"ts,mem_avail_kb,mem_free_kb,swap_free_kb,swap_total_kb,pswpin,pswpout,pgmajfault,allocstall,load1,cpu_line,fg_activity,top_procs" | Set-Content $csv
$end = (Get-Date).AddSeconds($DurationSec)
while ((Get-Date) -lt $end) {
    $t0 = Get-Date
    try { $o = Invoke-Tv $probe 30 } catch { "$(Get-Date -f o),ERROR $_" | Add-Content $csv; Start-Sleep $IntervalSec; continue }
    function V($p){ if($o -match "(?m)^$p[:\s]+(\d+)"){ $Matches[1] } else { '' } }
    $load = if($o -match '(?m)^(\d+\.\d+) \d+\.\d+ \d+\.\d+'){ $Matches[1] } else { '' }
    $cpu  = (($o -split "`n") | Where-Object { $_ -match '%cpu' } | Select-Object -First 1) -replace ',',';'
    $fg   = if($o -match 'mResumedActivity: ActivityRecord\{\S+ u0 (\S+)'){ $Matches[1] } else { '' }
    $top  = ((($o -split "`n") | Where-Object { $_ -match '^\s*\d+\s' } | ForEach-Object { ($_ -replace '\s+',' ').Trim() }) -join ' / ') -replace ',',';'
    $stall = [int](V 'allocstall_normal') + [int](V 'allocstall_movable')
    "$((Get-Date).ToString('o')),$(V 'MemAvailable'),$(V 'MemFree'),$(V 'SwapFree'),$(V 'SwapTotal'),$(V 'pswpin'),$(V 'pswpout'),$(V 'pgmajfault'),$stall,$load,$cpu,$fg,$top" | Add-Content $csv
    $wait = $IntervalSec - ((Get-Date) - $t0).TotalSeconds; if ($wait -gt 0) { Start-Sleep -Milliseconds ([int]($wait*1000)) }
}
[ordered]@{ label=$Label; start=$stamp; duration_sec=$DurationSec; interval_sec=$IntervalSec; notes=$Notes; serial=$script:Cfg.serial } |
    ConvertTo-Json | Set-Content "$csv.meta.json"
$csv
