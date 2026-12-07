@echo off
setlocal
set "LIVE_SCRIPT=%~dp0live.ps1"
if not exist "%LIVE_SCRIPT%" set "LIVE_SCRIPT=%~dp0scripts\live.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%LIVE_SCRIPT%" %*
set "LIVE_EXIT=%ERRORLEVEL%"
if errorlevel 1 echo Live setup did not finish. Read the message above before retrying.
pause
exit /b %LIVE_EXIT%
