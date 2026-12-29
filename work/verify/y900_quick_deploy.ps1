<#
.SYNOPSIS
    One-click deploy & bottleneck-capture helper for Lenovo Legion Y900 (HA2G8HTX).
    Windows PowerShell 5.1 compatible.

.EXAMPLE
    .\work\verify\y900_quick_deploy.ps1 -Mode diag
    .\work\verify\y900_quick_deploy.ps1 -Mode gmem
    .\work\verify\y900_quick_deploy.ps1 -Mode oq0
    .\work\verify\y900_quick_deploy.ps1 -Mode lean
    .\work\verify\y900_quick_deploy.ps1 -Mode 720p60-fsr1
    .\work\verify\y900_quick_deploy.ps1 -PullDiag
#>
[CmdletBinding()]
param(
    [ValidateSet("1080p30", "1080p60", "diag", "gmem", "oq0", "lean", "720p60-fsr1")]
    [string]$Mode = "diag",
    [string]$Serial = "HA2G8HTX",
    [string]$AdbPath = "D:\platform-tools\adb.exe",
    [switch]$PushPack,
    [switch]$PullDiag,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
$DeployPs1 = Join-Path $PSScriptRoot "deploy_to_phone.ps1"
$DeviceDir = Join-Path $RepoRoot "work\device"

if (-not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
    $cmd = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($cmd) { $AdbPath = $cmd.Source } else { throw "adb.exe not found: $AdbPath" }
}

if ($PullDiag) {
    $ts = Get-Date -Format "yyyyMMdd_HHmmss"
    $outDir = Join-Path $PSScriptRoot "y900_diag_$ts"
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
    Write-Host "==> Collecting Y900 diagnostic snapshot -> $outDir" -ForegroundColor Cyan

    $snap = @'
echo "=== TIME ==="
date
echo "=== PID & TOP -H ==="
PID=$(pidof com.swap2native)
echo "PID=$PID"
if [ -n "$PID" ]; then
    top -b -H -n 1 -p "$PID" | head -n 35
fi
echo "=== CPU FREQS ==="
for p in /sys/devices/system/cpu/cpufreq/policy*; do
    echo "$p: cur=$(cat $p/scaling_cur_freq) max=$(cat $p/scaling_max_freq) hwmax=$(cat $p/cpuinfo_max_freq) cpus=$(cat $p/related_cpus)"
done
echo "=== GPU FREQ ==="
for g in /sys/class/kgsl/kgsl-3d0/gpuclk /sys/class/kgsl/kgsl-3d0/max_gpuclk /sys/class/kgsl/kgsl-3d0/gpu_busy_percentage; do
    [ -r "$g" ] && echo "$g=$(cat $g)"
done
echo "=== BATTERY ==="
dumpsys battery | grep -E 'level|temperature|powered'
echo "=== THERMAL ==="
dumpsys thermalservice | grep -E 'Thermal Status|mName=(CPU|GPU|battery|skin|socd)' | head -n 45
echo "=== LATEST LOG ==="
ls -lt /storage/emulated/0/Android/data/com.swap2native/files/logs/ | head -n 5
'@
    $snap | & $AdbPath -s $Serial shell sh | Out-File -FilePath (Join-Path $outDir "snapshot.txt") -Encoding UTF8
    $latest = (& $AdbPath -s $Serial shell "ls -t /storage/emulated/0/Android/data/com.swap2native/files/logs/*.log | head -n 1").Trim()
    if ($latest) {
        & $AdbPath -s $Serial pull $latest (Join-Path $outDir (Split-Path -Leaf $latest))
    }
    Write-Host "Saved snapshot + latest log to $outDir" -ForegroundColor Green
    exit 0
}

$preset = "y900-16gb-1080p60"
$envPath = Join-Path $DeviceDir "env-y900-diag-gpuprof.txt"
$tempEnv = $null

switch ($Mode) {
    "1080p30"     { $preset = "y900-16gb-1080p30";     $envPath = Join-Path $DeviceDir "env-y900-0400DBB02626E000.txt" }
    "1080p60"     { $preset = "y900-16gb-1080p60";     $envPath = Join-Path $DeviceDir "env-y900-1080p60.txt" }
    "diag"        { $preset = "y900-16gb-1080p60";     $envPath = Join-Path $DeviceDir "env-y900-diag-gpuprof.txt" }
    "gmem"        {
        $preset = "y900-16gb-1080p60"
        $base = Get-Content -LiteralPath (Join-Path $DeviceDir "env-y900-diag-gpuprof.txt") -Raw -Encoding UTF8
        $tempEnv = Join-Path $env:TEMP "env-y900-gmem-0400DBB02626E000.txt"
        $content = ($base.TrimEnd() + "`nTU_DEBUG=gmem`n") -replace "`r`n", "`n"
        [System.IO.File]::WriteAllText($tempEnv, $content, (New-Object System.Text.UTF8Encoding($false)))
        $envPath = $tempEnv
    }
    "oq0"         { $preset = "y900-16gb-1080p60-oq0";  $envPath = Join-Path $DeviceDir "env-y900-diag-gpuprof.txt" }
    "lean"        { $preset = "y900-16gb-1080p60-lean"; $envPath = Join-Path $DeviceDir "env-y900-diag-gpuprof.txt" }
    "720p60-fsr1" { $preset = "y900-16gb-720p60-fsr1";  $envPath = Join-Path $DeviceDir "env-y900-720p60-fsr1.txt" }
}

$argsList = @(
    "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $DeployPs1,
    "-Serial", $Serial, "-AdbPath", $AdbPath,
    "-SkipApk", "-SkipDriver",
    "-PushOverlay", "-OverlayPreset", $preset,
    "-PushEnv", "-EnvFile", $envPath
)
if ($PushPack) { $argsList += "-PushPack" }
if ($DryRun)   { $argsList += "-DryRun" }

Write-Host "==> Deploying Y900 mode='$Mode' (preset=$preset, env=$envPath)" -ForegroundColor Cyan
try {
    & powershell.exe @argsList
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if (-not $DryRun) {
        # Mandatory restart so TU_DEBUG / overlay / env take full effect (Mesa reads TU_DEBUG once per process)
        & $AdbPath -s $Serial shell "am force-stop com.swap2native"
        Write-Host "`nForce-stopped com.swap2native (required for TU_DEBUG/overlay reload). Launch from Swap2-Native and drive in heavy Open World!" -ForegroundColor Green
        if ($Mode -in @("diag","gmem","oq0","lean")) {
            Write-Host "After ~60-90s of driving, run: .\work\verify\y900_quick_deploy.ps1 -PullDiag" -ForegroundColor Yellow
        }
    }
} finally {
    if ($tempEnv -and (Test-Path -LiteralPath $tempEnv)) { Remove-Item -LiteralPath $tempEnv -Force }
}
