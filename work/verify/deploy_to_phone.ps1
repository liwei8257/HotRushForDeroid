<#
.SYNOPSIS
    Deploy Swap2-Native 0.2.7-beta, Turnip driver, external profile, android-pack
    (with 42,914-shader v-ae007b6c56ae library), optional .nup, UE5 _P.pak overlay,
    and per-game env file for Hot Wheels Infinite Rush (0400DBB02626E000) via ADB.

.DESCRIPTION
    Windows PowerShell 5.1 compatible deployment helper audited and finalized against
    Swap2-Native 0.2.7-beta (package: com.swap2native, universal libnxhost.so,
    DMSH_VK_CHAIN=ae007b6c56ae, DMSH_VK_ABI=7e14cf450ab9).
    Performs local and on-device safety checks before every ADB action.
    Does not push the 15 GB .nup unless -PushNup is explicitly specified.

.EXAMPLE
    .\deploy_to_phone.ps1 -Serial RFCW7171HKF -SkipApk -SkipDriver -PushPack -PushOverlay -OverlayPreset 8gen2-8gb -PushEnv
.EXAMPLE
    .\deploy_to_phone.ps1 -Serial RFCW7171HKF -PushPack -PushNup -PushOverlay -PushEnv -GrantAllFilesAccess
.EXAMPLE
    .\deploy_to_phone.ps1 -Serial RFCW7171HKF -Logcat
#>
[CmdletBinding()]
param(
    [string]$Serial = "",
    [string]$AdbPath = "",
    [string]$PackageName = "com.swap2native",
    [string]$TitleId = "0400DBB02626E000",

    [string]$ApkPath = "",
    [string]$TurnipZipPath = "",
    [string]$ProfileDir = "",
    [string]$PackDir = "",
    [string]$NupPath = "",
    [string]$EnvFile = "",

    [ValidateSet("8gen2-8gb", "8gen2-8gb-60fps-test", "y900-16gb-1080p30", "y900-16gb-1080p60", "y900-16gb-1080p60-oq0", "y900-16gb-1080p60-lean", "y900-16gb-720p60-fsr1")]
    [string]$OverlayPreset = "8gen2-8gb",
    [string]$OverlayBaseDir = "",

    [switch]$SkipApk,
    [switch]$SkipDriver,
    [switch]$SkipProfile,
    [switch]$PushPack,
    [switch]$PushNup,
    [switch]$PushOverlay,
    [switch]$PushEnv,
    [switch]$EnableOverlayInEnv,
    [switch]$GrantAllFilesAccess,
    [switch]$Logcat,
    [string]$LogOut = "",
    [switch]$PullAppLogs,
    [string]$PullLogsDir = "",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$ExpectedVkChain = "ae007b6c56ae"

$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
if (-not $AdbPath) {
    $adbCmd = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($adbCmd) {
        $AdbPath = $adbCmd.Source
    } else {
        $AdbPath = "D:\platform-tools\adb.exe"
    }
}
if (-not $ApkPath)        { $ApkPath        = Join-Path $RepoRoot "downloads\swap2-native-0.2.7-beta.apk" }
if (-not $TurnipZipPath)  { $TurnipZipPath  = Join-Path $RepoRoot "downloads\Swap2-Turnip-da3f9ea9b1-release.zip" }
if (-not $ProfileDir)     { $ProfileDir     = Join-Path $RepoRoot "work\profile\0400DBB02626E000" }
if (-not $PackDir)        { $PackDir        = Join-Path $RepoRoot "work\pack\android-pack" }
if (-not $NupPath)        { $NupPath        = Join-Path $RepoRoot "HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup" }
if (-not $EnvFile)        { $EnvFile        = Join-Path $RepoRoot "work\ue5-config\presets\env-0400DBB02626E000.txt" }
if (-not $OverlayBaseDir) { $OverlayBaseDir = Join-Path $RepoRoot "work\ue5-config\overlays" }
if (-not $LogOut)         { $LogOut         = Join-Path $RepoRoot "work\verify\swap2_logcat.txt" }
if (-not $PullLogsDir)    { $PullLogsDir    = Join-Path $RepoRoot "work\verify\app_logs" }

# --- Helpers ---

function Write-Step {
    param([string]$Message)
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Write-WarnLine {
    param([string]$Message)
    Write-Host "WARNING: $Message" -ForegroundColor Yellow
}

function Get-AdbBaseArgs {
    if ($Serial) {
        return @("-s", $Serial)
    }
    return @()
}

function Invoke-Adb {
    param(
        [string[]]$Arguments,
        [switch]$CaptureOutput,
        [switch]$AllowFailure
    )
    $fullArgs = (Get-AdbBaseArgs) + $Arguments
    if ($DryRun) {
        Write-Host ("[DRY-RUN] `"{0}`" {1}" -f $AdbPath, ($fullArgs -join " ")) -ForegroundColor DarkGray
        if ($CaptureOutput) { return "" }
        return
    }
    if ($CaptureOutput) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $out = & $AdbPath @fullArgs 2>&1 | ForEach-Object { $_.ToString() }
            $code = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
        if ($code -ne 0 -and -not $AllowFailure) {
            throw ("adb failed (exit {0}): adb {1}`n{2}" -f $code, ($fullArgs -join " "), ($out -join "`n"))
        }
        return ($out -join "`n")
    } else {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            & $AdbPath @fullArgs
            $code = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
        if ($code -ne 0 -and -not $AllowFailure) {
            throw ("adb failed (exit {0}): adb {1}" -f $code, ($fullArgs -join " "))
        }
    }
}

function Assert-LocalFile {
    param([string]$Path, [string]$Label)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "$Label not found: $Path"
    }
}

function Assert-LocalDir {
    param([string]$Path, [string]$Label)
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
        throw "$Label directory not found: $Path"
    }
}

# --- 1. Preflight checks ---

Write-Step "Checking ADB and connected devices"
Assert-LocalFile -Path $AdbPath -Label "adb.exe"

if ($TitleId -cnotmatch '^[0-9A-F]{16}$') {
    throw "TitleId must be 16 uppercase hex characters (required by Profile.java): $TitleId"
}

$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
    $devicesOut = & $AdbPath devices -l 2>&1 | ForEach-Object { $_.ToString() }
    $devCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $prevEap
}
if ($devCode -ne 0) {
    throw "Failed to run 'adb devices -l': $($devicesOut -join "`n")"
}
$onlineDevices = @()
foreach ($line in $devicesOut) {
    if ($line -match '^(\S+)\s+device(\s|$)') {
        $onlineDevices += $Matches[1]
    }
}
Write-Host ($devicesOut -join "`n")

if ($onlineDevices.Count -eq 0) {
    throw "No authorized Android device connected. Enable USB debugging and authorize this PC."
}
if ($Serial) {
    if ($onlineDevices -notcontains $Serial) {
        throw "Requested device '$Serial' is not online. Online devices: $($onlineDevices -join ', ')"
    }
} else {
    if ($onlineDevices.Count -gt 1) {
        throw "Multiple devices connected ($($onlineDevices -join ', ')). Pass -Serial <id>."
    }
    $Serial = $onlineDevices[0]
    Write-Host "Auto-selected device: $Serial"
}

# --- 2. Logcat-only / Pull-logs fast paths ---

if ($PullAppLogs) {
    Write-Step "Pulling Swap2-Native app logs from /sdcard/Android/data/$PackageName/files/logs/"
    if (-not $DryRun) {
        New-Item -ItemType Directory -Path $PullLogsDir -Force | Out-Null
    }
    Invoke-Adb -Arguments @("pull", "/sdcard/Android/data/$PackageName/files/logs/.", $PullLogsDir) -AllowFailure
}

if ($Logcat) {
    Write-Step "Capturing logcat (Swap2Native, nxpack, AndroidRuntime, DEBUG, libc) -> $LogOut"
    Write-Host "Press Ctrl+C to stop logcat capture." -ForegroundColor Yellow
    if (-not $DryRun) {
        $logParent = Split-Path -Parent $LogOut
        if ($logParent -and -not (Test-Path -LiteralPath $logParent)) {
            New-Item -ItemType Directory -Path $logParent -Force | Out-Null
        }
        Invoke-Adb -Arguments @("logcat", "-c")
        $lcArgs = (Get-AdbBaseArgs) + @("logcat", "-v", "time", "Swap2Native:V", "nxpack:V", "AndroidRuntime:E", "DEBUG:V", "libc:V", "*:S")
        & $AdbPath @lcArgs | Tee-Object -FilePath $LogOut
    } else {
        Invoke-Adb -Arguments @("logcat", "-c")
        Invoke-Adb -Arguments @("logcat", "-v", "time", "Swap2Native:V", "nxpack:V", "AndroidRuntime:E", "DEBUG:V", "libc:V", "*:S")
    }
    exit 0
}

# --- 3. Install APK ---

if (-not $SkipApk) {
    Write-Step "Installing Swap2-Native APK"
    Assert-LocalFile -Path $ApkPath -Label "Swap2-Native APK"
    Invoke-Adb -Arguments @("install", "-r", $ApkPath)
    if (-not $DryRun) {
        $pkgCheck = Invoke-Adb -Arguments @("shell", "pm", "list", "packages", $PackageName) -CaptureOutput
        if ($pkgCheck -notmatch "package:$([regex]::Escape($PackageName))") {
            Write-WarnLine "Expected package '$PackageName' not found in 'pm list packages': $pkgCheck"
        } else {
            Write-Host "Verified installed package: $PackageName" -ForegroundColor Green
        }
    }
}

if ($GrantAllFilesAccess) {
    Write-Step "Granting MANAGE_EXTERNAL_STORAGE to $PackageName"
    Invoke-Adb -Arguments @("shell", "appops", "set", "--uid", $PackageName, "MANAGE_EXTERNAL_STORAGE", "allow") -AllowFailure
}

# --- 4. Ensure Switch2Layout and app external directories exist ---

$remoteSwitch2   = "/sdcard/Switch2"
$remoteGames     = "$remoteSwitch2/Games"
$remoteWork      = "$remoteSwitch2/Work/$TitleId"
$remoteMods      = "$remoteSwitch2/Mods/$TitleId"
$remoteProfile   = "$remoteSwitch2/profiles/$TitleId"
$remoteDrivers   = "$remoteSwitch2/drivers"
$remoteShaders   = "$remoteSwitch2/Shaders"
$remoteOverlay   = "$remoteMods/ue5-preset/romfs"
$remoteAppFiles  = "/sdcard/Android/data/$PackageName/files"
$remoteAppDrv    = "$remoteAppFiles/gpu_drivers"

Write-Step "Creating on-device directory layout"
$mkdirCmd = "mkdir -p '$remoteGames' '$remoteWork' '$remoteMods' '$remoteProfile' '$remoteDrivers' '$remoteShaders' '$remoteAppDrv'"
Invoke-Adb -Arguments @("shell", $mkdirCmd)

# --- 5. Push Turnip driver zip ---

if (-not $SkipDriver) {
    Write-Step "Pushing Swap2-Turnip driver zip"
    Assert-LocalFile -Path $TurnipZipPath -Label "Turnip driver zip"
    $zipName = Split-Path -Leaf $TurnipZipPath
    # GpuDriver.zipFolder() auto-lists zips in /sdcard/Android/data/<pkg>/files/gpu_drivers/
    # under Settings -> GPU driver -> Install...
    Invoke-Adb -Arguments @("push", $TurnipZipPath, "$remoteAppDrv/$zipName")
    # Also mirror to /sdcard/Switch2/drivers/ as a backup for manual document picker
    Invoke-Adb -Arguments @("push", $TurnipZipPath, "$remoteDrivers/$zipName")
    Write-Host "Driver zip staged at $remoteAppDrv/$zipName." -ForegroundColor Green
}

# --- 6. Push external game profile ---

if (-not $SkipProfile) {
    Write-Step "Pushing external profile -> $remoteProfile/"
    Assert-LocalDir -Path $ProfileDir -Label "External profile"
    $gameTsv = Join-Path $ProfileDir "game.tsv"
    Assert-LocalFile -Path $gameTsv -Label "Profile game.tsv"

    # Safety check: 0.2.7-beta libnxhost.so does not support UE_SET rows
    if (Select-String -LiteralPath $gameTsv -Pattern '^ue_set\t' -Quiet) {
        throw "ABORT: $gameTsv contains 'ue_set' rows, which Swap2-Native 0.2.7-beta libnxhost.so rejects as unknown row UE_SET!"
    }

    Invoke-Adb -Arguments @("push", $gameTsv, "$remoteProfile/game.tsv")
    foreach ($optFile in @("bf_want.tsv", "pso_manifest.tsv", "shader_map.tsv", "shader_facts.tsv", "shader_pairs.tsv", "pso_pairs.tsv", "patches.py")) {
        $optPath = Join-Path $ProfileDir $optFile
        if (Test-Path -LiteralPath $optPath -PathType Leaf) {
            Invoke-Adb -Arguments @("push", $optPath, "$remoteProfile/$optFile")
        }
    }
    Write-Host "External profile pushed to $remoteProfile/." -ForegroundColor Green
}

# --- 7. Optional: Push PC-made android-pack ---

if ($PushPack) {
    Write-Step "Pushing android-pack -> $remoteWork/android-pack/"
    Assert-LocalDir -Path $PackDir -Label "android-pack"
    Assert-LocalFile -Path (Join-Path $PackDir "pack.tsv") -Label "pack.tsv"
    Assert-LocalFile -Path (Join-Path $PackDir "game_profile.tsv") -Label "game_profile.tsv"

    # Safety checks for Swap2-Native 0.2.7-beta compatibility
    $gpPath = Join-Path $PackDir "game_profile.tsv"
    if (Select-String -LiteralPath $gpPath -Pattern '^UE_SET\t' -Quiet) {
        throw "ABORT: $gpPath contains UE_SET rows; Swap2-Native 0.2.7-beta libnxhost.so will fail dm_game_load()."
    }
    $fixupsPath = Join-Path $PackDir "main.fixups.tsv"
    if (Test-Path -LiteralPath $fixupsPath -PathType Leaf) {
        $badCv = Select-String -LiteralPath $fixupsPath -Pattern 'UE_CVAR:([^\t\s]+)' | Where-Object {
            $_.Matches[0].Groups[1].Value.Length -ge 32
        }
        if ($badCv) {
            throw "ABORT: $fixupsPath contains >=32-char UE_CVAR name(s) ($($badCv.Line -join ', ')) which trigger FATAL abort in 0.2.7-beta libnxhost.so!"
        }
    }
    $vkLib = Join-Path $PackDir "shaders\v-$ExpectedVkChain\dmsh_vk.lib"
    if (-not (Test-Path -LiteralPath $vkLib -PathType Leaf)) {
        Write-WarnLine "Expected 0.2.7-beta shader library not found at $vkLib; PackFind will not auto-adopt the pack as READY."
    } else {
        $libMiB = [math]::Round((Get-Item -LiteralPath $vkLib).Length / 1MB, 1)
        Write-Host "Verified 0.2.7-beta shader library: v-$ExpectedVkChain/dmsh_vk.lib ($libMiB MiB)" -ForegroundColor Green
    }

    Invoke-Adb -Arguments @("shell", "mkdir -p '$remoteWork/android-pack'")
    Invoke-Adb -Arguments @("push", "$PackDir/.", "$remoteWork/android-pack/")
    Write-Host "android-pack pushed to $remoteWork/android-pack/." -ForegroundColor Green
}

# --- 8. Optional: Push UE5 _P.pak + companion .utoc/.ucas RomFS overlay ---

if ($PushOverlay) {
    $localPakDir = Join-Path $OverlayBaseDir "$OverlayPreset\hotwheels3\Content\Paks"
    $overlayFiles = @("pakchunk0-Switch2_P.pak", "pakchunk0-Switch2_P.utoc", "pakchunk0-Switch2_P.ucas")
    Write-Step "Pushing UE5 _P overlay (${OverlayPreset}: .pak/.utoc/.ucas) -> $remoteOverlay/hotwheels3/Content/Paks/"
    foreach ($of in $overlayFiles) {
        Assert-LocalFile -Path (Join-Path $localPakDir $of) -Label "UE5 overlay file $of ($OverlayPreset)"
    }
    Invoke-Adb -Arguments @("shell", "mkdir -p '$remoteOverlay/hotwheels3/Content/Paks'; rm -f '$remoteOverlay/hotwheels3/Content/Paks/pakchunk99-Switch2_P.'*")
    foreach ($of in $overlayFiles) {
        Invoke-Adb -Arguments @("push", (Join-Path $localPakDir $of), "$remoteOverlay/hotwheels3/Content/Paks/$of")
    }
    Write-Host "Overlay pushed (pakchunk0-Switch2_P.{pak,utoc,ucas}; stale pakchunk99 removed). Ensure DM_ROMFS_OVERLAY=$remoteOverlay is active in env-$TitleId.txt." -ForegroundColor Green
}

# --- 9. Optional: Push .nup (with free-space check) ---

if ($PushNup) {
    Write-Step "Checking free storage on /sdcard before pushing .nup"
    Assert-LocalFile -Path $NupPath -Label "Game .nup"
    $nupItem = Get-Item -LiteralPath $NupPath
    $nupBytes = $nupItem.Length
    $nupGiB = [math]::Round($nupBytes / 1GB, 2)
    $requiredKiB = [long][math]::Ceiling(($nupBytes + 2GB) / 1KB)

    if (-not $DryRun) {
        $dfOut = Invoke-Adb -Arguments @("shell", "df -k /sdcard | tail -n 1") -CaptureOutput
        $cols = ($dfOut.Trim() -split '\s+')
        if ($cols.Count -ge 4 -and $cols[3] -match '^\d+$') {
            $availKiB = [long]$cols[3]
            $availGiB = [math]::Round($availKiB / 1MB, 2)
            Write-Host "NUP size: $nupGiB GiB | /sdcard available: $availGiB GiB (requiring >=2 GiB headroom)"
            if ($availKiB -lt $requiredKiB) {
                throw "Insufficient free space on /sdcard ($availGiB GiB available, need ~$([math]::Round($requiredKiB / 1MB, 2)) GiB including headroom)."
            }
        } else {
            Write-WarnLine "Could not parse 'df -k /sdcard' output: $dfOut"
        }
    }

    $nupName = $nupItem.Name
    Write-Step "Pushing .nup ($nupGiB GiB) -> $remoteGames/$nupName"
    Invoke-Adb -Arguments @("push", $NupPath, "$remoteGames/$nupName")
    Write-Host ".nup pushed to $remoteGames/$nupName." -ForegroundColor Green
}

# --- 10. Optional: Push per-game env-<titleId>.txt ---

if ($PushEnv) {
    Write-Step "Pushing per-game env file -> $remoteAppFiles/env-$TitleId.txt"
    Assert-LocalFile -Path $EnvFile -Label "Env file"

    $forbidden = Select-String -LiteralPath $EnvFile -Pattern '^\s*(DM_SAVE|DM_ROMFS|DM_TEMP|DM_ROOT|DM_AOC_DIR|HOME)='
    if ($forbidden) {
        Write-WarnLine "env-$TitleId.txt contains launcher-protected key(s) ignored on com.swap2native: $($forbidden.Line -join '; ')"
    }

    $tmpEnv = Join-Path $env:TEMP ("env-" + $TitleId + ".lf.txt")
    $raw = Get-Content -LiteralPath $EnvFile -Raw -Encoding UTF8
    if ($EnableOverlayInEnv -or $PushOverlay) {
        $raw = $raw -replace '(?m)^#\s*(DM_ROMFS_OVERLAY=/sdcard/Switch2/Mods/0400DBB02626E000/ue5-preset/romfs)', '$1'
    }
    $lf = $raw -replace "`r`n", "`n"
    if (-not $DryRun) {
        [System.IO.File]::WriteAllText($tmpEnv, $lf, (New-Object System.Text.UTF8Encoding($false)))
    }
    try {
        Invoke-Adb -Arguments @("push", $tmpEnv, "$remoteAppFiles/env-$TitleId.txt")
        # chmod 666 required per android/TESTING.md so the app UID can read shell-pushed files
        Invoke-Adb -Arguments @("shell", "chmod", "666", "$remoteAppFiles/env-$TitleId.txt")
    } finally {
        if (Test-Path -LiteralPath $tmpEnv) { Remove-Item -LiteralPath $tmpEnv -Force }
    }
    Write-Host "env-$TitleId.txt pushed and chmod 666 applied." -ForegroundColor Green
}

Write-Step "Deployment steps completed"
Write-Host "Next on phone:"
Write-Host "  1. Open Swap2-Native -> verify All files access is granted."
Write-Host "  2. Settings -> GPU driver -> Install -> select Swap2-Turnip-da3f9ea9b1-release.zip (REQUIRED on S23 stock V@0676.71)."
Write-Host "  3. Home -> Add game (or Refresh) -> pick /sdcard/Switch2/Games/ (auto-adopts Work/$TitleId/android-pack as READY)."
Write-Host "  4. Capture logs from PC: .\deploy_to_phone.ps1 -Serial $Serial -Logcat"
