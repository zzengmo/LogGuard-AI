@echo off
if exist "%~dp0LogGuard AI.exe" (
  start "" "%~dp0LogGuard AI.exe"
  exit /b
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_monitor.ps1"
if errorlevel 1 pause
