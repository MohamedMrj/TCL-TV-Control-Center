# Read-only performance sampler. Start it, then play the video on the TV; Ctrl+C or -DurationSec ends it.
#   pwsh -NoProfile -File sample.ps1 -Label tvbro-movie -DurationSec 600 -IntervalSec 5
# Output (data/benchmarks/): <label>-<ts>.csv, <label>-<ts>.logcat.txt (codec/memory-kill events), .meta.json
# Per sample: RAM/swap/CPU/CPU-freq, foreground app, foreground app jank stats (gfxinfo). Missing values stay empty.
# Note: gfxinfo counters are cumulative since the app's process started; we reset the foreground app's counters
# the first time we see it (harmless, only clears frame statistics).
param([ValidatePattern('^[\w-]+$')][string]$Label='manual',[int]$DurationSec=120,[ValidateRange(2,60)][int]$IntervalSec=5,[string]$Notes='')
. "$PSScriptRoot\..\connection\common.ps1"
Connect-Tv
Write-Host "Connected to verified TV. Sampling '$Label' for $DurationSec s every $IntervalSec s - start the video now. Ctrl+C stops early (data is saved per sample)."
$stamp = Get-Date -Format yyyyMMdd-HHmmss
$base = "$script:Root\data\benchmarks\$Label-$stamp"
New-Item -ItemType Directory -Force "$script:Root\data\benchmarks" | Out-Null
$csv = "$base.csv"

$probe = 'grep -E "^(MemAvailable|MemFree|SwapTotal|SwapFree):" /proc/meminfo; grep -E "^(pswpin|pswpout|pgmajfault|allocstall_normal|allocstall_movable) " /proc/vmstat; cat /proc/loadavg; grep -E "eth0:|wlan0:" /proc/net/dev; echo FREQ $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq /sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq 2>/dev/null); top -b -n 1 -m 12 2>/dev/null | sed -n "4p;7,14p"; dumpsys activity activities | grep -m1 mResumedActivity; echo THREADS; top -H -b -n 1 -m 10 2>/dev/null | sed -n "8,17p"'
"ts,mem_avail_kb,mem_free_kb,swap_free_kb,swap_total_kb,pswpin,pswpout,pgmajfault,allocstall,load1,cpu_line,freq_little_khz,freq_big_khz,fg_activity,fg_frames,fg_janky_pct,fg_p50_ms,fg_p90_ms,fg_p99_ms,fg_missed_vsync,top_procs,top_threads,rx_eth0_bytes,rx_wlan0_bytes" | Set-Content $csv

# Background logcat (codec init + lmkd/AM kills). Started 'now' so old log lines are not included.
$logArgs = @('-s',$script:Cfg.address,'logcat','-T','1','-v','time','MediaCodec:V','ACodec:V','CCodec:V','OMXClient:V','OMX:V','cr_MediaCodecBridge:V','cr_MediaCodecUtil:V','chromium:I','lmkd:V','ActivityManager:W','*:S')
$lc = Start-Process -FilePath $script:Adb -ArgumentList $logArgs -RedirectStandardOutput "$base.logcat.txt" -NoNewWindow -PassThru
$reset = @{}
$end = (Get-Date).AddSeconds($DurationSec)
try {
while ((Get-Date) -lt $end) {
    $t0 = Get-Date
    try { $o = Invoke-Tv $probe 30 } catch { "$(Get-Date -f o),ERROR $_" | Add-Content $csv; Start-Sleep $IntervalSec; continue }
    $thrPart = ''; if ($o -match '(?s)\nTHREADS\n(.*)$') { $thrPart = $Matches[1]; $o = $o -replace '(?s)\nTHREADS\n.*$','' }
    $thr = ((($thrPart -split "`n") | Where-Object { $_ -match '^\s*\d+\s' } | ForEach-Object { ($_ -replace '\s+',' ').Trim() } | ForEach-Object { $x=$_ -split ' '; if($x.Count -ge 12){ '{0}%:{1}@{2}' -f $x[8],($x[11..($x.Count-1)] -join '_'),$x[-1] } }) -join ' / ') -replace ',',';'
    function V($p){ if($o -match "(?m)^$p[:\s]+(\d+)"){ $Matches[1] } else { '' } }
    $load = if($o -match '(?m)^(\d+\.\d+) \d+\.\d+ \d+\.\d+'){ $Matches[1] } else { '' }
    $cpu  = (($o -split "`n") | Where-Object { $_ -match '%cpu' } | Select-Object -First 1) -replace ',',';'
    $fgFull = if($o -match 'mResumedActivity: ActivityRecord\{\S+ u0 (\S+)'){ $Matches[1] } else { '' }
    $pkg = ($fgFull -split '/')[0]
    $rxe=''; $rxw=''; if($o -match '(?m)^\s*eth0:\s*(\d+)'){ $rxe=$Matches[1] }; if($o -match '(?m)^\s*wlan0:\s*(\d+)'){ $rxw=$Matches[1] }
    $f0=''; $f2=''; if($o -match 'FREQ (\d+) (\d+)'){ $f0=$Matches[1]; $f2=$Matches[2] }
    $top  = ((($o -split "`n") | Where-Object { $_ -match '^\s*\d+\s' } | ForEach-Object { ($_ -replace '\s+',' ').Trim() }) -join ' / ') -replace ',',';'
    $fr=''; $jk=''; $p50=''; $p90=''; $p99=''; $mv=''
    if ($pkg -match '^[a-zA-Z]\w*(\.\w+)+$') {
        try {
            if (-not $reset[$pkg]) { Invoke-Tv "dumpsys gfxinfo $pkg reset" 15 | Out-Null; $reset[$pkg]=$true }
            else {
                $g = Invoke-Tv "dumpsys gfxinfo $pkg" 20
                if($g -match 'Total frames rendered: (\d+)'){ $fr=$Matches[1] }
                if($g -match 'Janky frames: \d+ \(([\d.]+)%\)'){ $jk=$Matches[1] }
                if($g -match '50th percentile: (\d+)ms'){ $p50=$Matches[1] }
                if($g -match '90th percentile: (\d+)ms'){ $p90=$Matches[1] }
                if($g -match '99th percentile: (\d+)ms'){ $p99=$Matches[1] }
                if($g -match 'Number Missed Vsync: (\d+)'){ $mv=$Matches[1] }
            }
        } catch { }
    }
    $stall = [int](V 'allocstall_normal') + [int](V 'allocstall_movable')
    "$((Get-Date).ToString('o')),$(V 'MemAvailable'),$(V 'MemFree'),$(V 'SwapFree'),$(V 'SwapTotal'),$(V 'pswpin'),$(V 'pswpout'),$(V 'pgmajfault'),$stall,$load,$cpu,$f0,$f2,$fgFull,$fr,$jk,$p50,$p90,$p99,$mv,$top,$thr,$rxe,$rxw" | Add-Content $csv
    Write-Host ("[{0:HH:mm:ss}] availRAM={1}MB swapFree={2}MB cpuFreq={3}/{4}MHz fg={5} jank={6}% p99={7}ms" -f (Get-Date), [int]((V 'MemAvailable')/1024), [int]((V 'SwapFree')/1024), [int]([double]"0$f0"/1000), [int]([double]"0$f2"/1000), $pkg, $jk, $p99)
    $wait = $IntervalSec - ((Get-Date) - $t0).TotalSeconds; if ($wait -gt 0) { Start-Sleep -Milliseconds ([int]($wait*1000)) }
}
} finally {
    if ($lc -and -not $lc.HasExited) { Stop-Process -Id $lc.Id -Force }
    [ordered]@{ label=$Label; start=$stamp; duration_sec=$DurationSec; interval_sec=$IntervalSec; notes=$Notes; serial=$script:Cfg.serial } | ConvertTo-Json | Set-Content "$csv.meta.json"
}
Write-Host "Saved: $csv"
Write-Host "Logcat: $base.logcat.txt"
