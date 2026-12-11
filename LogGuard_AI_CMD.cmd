@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_monitor.ps1" -Console
if errorlevel 1 pause
