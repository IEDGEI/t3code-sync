param(
    [string]$ConfigPath = (Join-Path $env:USERPROFILE '.t3\tools\codex-autosync\config.json'),
    [string]$PythonExe,
    [switch]$PrepareOnly,
    [switch]$Disable,
    [switch]$SkipPairing
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'shortcut.ps1')
if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) { throw 'Run Install.cmd first, or provide -ConfigPath for a custom install.' }
$ConfigPath = (Resolve-Path -LiteralPath $ConfigPath).Path
if (-not $PythonExe) {
    $candidates = @((Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source))
    $candidates += @(Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python*\python.exe') -File -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -ExpandProperty FullName)
    $PythonExe = $candidates | Where-Object { $_ -notlike '*\Microsoft\WindowsApps\*' } | Select-Object -First 1
}
if (-not $PythonExe -or -not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) { throw 'Python 3.9+ is required. Specify -PythonExe if needed.' }
$setup = Join-Path $PSScriptRoot 'live_setup.py'
$liveConfig = Join-Path (Split-Path -Parent $ConfigPath) 'live-mode\config.json'
$startup = Join-Path ([Environment]::GetFolderPath('Startup')) 'T3 Code Live Host.lnk'
$desktop = Join-Path ([Environment]::GetFolderPath('Desktop')) 'T3 Code (Live Sync).lnk'
if ($Disable) {
    $result = & $PythonExe $setup revert --config $liveConfig
    if ($LASTEXITCODE -ne 0) { throw ($result -join "`n") }
    foreach ($link in @($startup, $desktop)) {
        if (Test-Path -LiteralPath $link -PathType Leaf) {
            $current = Read-T3Shortcut $link
            if ($current.Arguments.Contains((Join-Path (Split-Path -Parent $liveConfig) 'live_host.py'))) {
                Remove-Item -LiteralPath $link
            }
        }
    }
    Write-Output 'Live mode is disabled. Close and reopen T3 using your original shortcut.'
    exit 0
}
$result = & $PythonExe $setup prepare --config $ConfigPath
if ($LASTEXITCODE -ne 0) { throw ($result -join "`n") }
if ($PrepareOnly) { $result; exit 0 }
$result = & $PythonExe $setup activate --config $liveConfig
if ($LASTEXITCODE -ne 0) { throw ($result -join "`n") }
$config = Get-Content -LiteralPath $liveConfig -Raw -Encoding UTF8 | ConvertFrom-Json
$pythonw = Join-Path (Split-Path -Parent $config.python_exe) 'pythonw.exe'
$folder = Split-Path -Parent $liveConfig
$script = Join-Path $folder 'live_host.py'
[T3Sync.Shortcuts]::Save($startup, $pythonw, ('"' + $script + '" --start'), $folder, $config.t3_exe)
[T3Sync.Shortcuts]::Save($desktop, $pythonw, ('"' + $script + '" --open'), $folder, $config.t3_exe)
if (-not $SkipPairing) {
    & $PythonExe $script --config $liveConfig --pair-desktop
    if ($LASTEXITCODE -ne 0) { throw 'Host started, but desktop pairing needs to be retried. See docs/LIVE-SYNC.md.' }
}
Write-Output 'Live host enabled. It starts at Windows sign-in and stays running when the T3 window closes.'
Write-Output 'Connect the laptop to this same host using the same T3 Connect account. See docs/LIVE-SYNC.md.'
