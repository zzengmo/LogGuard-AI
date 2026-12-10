param()
$ErrorActionPreference='Stop'
$launcher=Join-Path $PSScriptRoot 'run_monitor.ps1'
$quotedLauncher='"'+$launcher+'"'
Start-Process -FilePath powershell.exe -Verb RunAs -WindowStyle Normal -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$quotedLauncher)
