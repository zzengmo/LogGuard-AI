param([int]$Port=8766,[switch]$NoNative,[switch]$NoWatch,[switch]$Background,[switch]$NoBrowser,[switch]$Web)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1';$env:LOGGUARD_FORCE_CPU='1'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Test-Path -LiteralPath $python)){throw 'Python environment missing. Run setup_monitor.ps1 first.'}
if($Web){
 $webArgs=@{Port=$Port;NoNative=$NoNative;NoWatch=$NoWatch;NoBrowser=$NoBrowser}
 & (Join-Path $PSScriptRoot 'run_monitor_web.ps1') @webArgs
 exit $LASTEXITCODE
}
$url="http://127.0.0.1:$Port";$running=$false
try{
 $existing=Invoke-RestMethod -Uri ($url+'/api/app') -TimeoutSec 2
 if($existing.app -eq 'LogGuard AI Realtime'){
  if($existing.ui_mode -eq 'console'){$running=$true}
  else{
   $session=Invoke-RestMethod -Uri ($url+'/api/session') -TimeoutSec 2
   Invoke-RestMethod -Uri ($url+'/api/shutdown') -Method Post -Headers @{'X-LogGuard-Token'=$session.token} -ContentType 'application/json' -Body '{}' -TimeoutSec 3 | Out-Null
   Start-Sleep -Seconds 2
  }
 }
}catch{}
if(-not $running){
 $bootFolder=Join-Path $PSScriptRoot 'work\monitor_boot'
 New-Item -ItemType Directory -Path $bootFolder -Force | Out-Null
 $stdout=Join-Path $bootFolder "server_$Port.stdout.log";$stderr=Join-Path $bootFolder "server_$Port.stderr.log"
 $params=@('-u',('"'+(Join-Path $PSScriptRoot 'tools\monitor_server.py')+'"'),'--port',[string]$Port,'--console','--no-browser')
 if($NoNative){$params+='--no-native'};if($NoWatch){$params+='--no-watch'}
 $appProcess=Start-Process -FilePath $python -ArgumentList $params -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
 for($attempt=0;$attempt -lt 100;$attempt++){
  try{$ready=Invoke-RestMethod -Uri ($url+'/api/app') -TimeoutSec 1;if($ready.app -eq 'LogGuard AI Realtime'){$running=$true;break}}catch{}
  if($appProcess.HasExited){throw 'Monitor startup failed. Check work\monitor_boot.'}
  Start-Sleep -Milliseconds 200
 }
 if(-not $running){throw 'Monitor startup timeout. Check work\monitor_boot.'}
}
if($Background -or $NoBrowser){exit 0}
& $python -u (Join-Path $PSScriptRoot 'tools\monitor_console.py') --port $Port
exit $LASTEXITCODE
