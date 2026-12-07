@echo off
setlocal
set "LIVE_SCRIPT=%~dp0live.ps1"
if not exist "%LIVE_SCRIPT%" set "LIVE_SCRIPT=%~dp0scripts\live.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%LIVE_SCRIPT%" -Disable %*
set "LIVE_EXIT=%ERRORLEVEL%"
pause
exit /b %LIVE_EXIT%
