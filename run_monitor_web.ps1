param([int]$Port=8766,[switch]$NoBrowser,[switch]$NoNative,[switch]$NoWatch)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1';$env:LOGGUARD_FORCE_CPU='1'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Test-Path -LiteralPath $python)){throw 'Python 실행 환경이 없습니다. setup_monitor.ps1을 먼저 실행하세요.'}
$url="http://127.0.0.1:$Port"
try {
 $existing=Invoke-RestMethod -Uri ($url+'/api/app') -TimeoutSec 2
 if($existing.app -eq 'LogGuard AI Realtime') {
  if(-not $NoBrowser){Start-Process -FilePath $url}
  Write-Output 'LogGuard AI가 이미 실행 중입니다.'
  exit 0
 }
} catch {}
$params=@('-u',(Join-Path $PSScriptRoot 'tools\monitor_server.py'),'--port',[string]$Port)
if($NoBrowser){$params+='--no-browser'};if($NoNative){$params+='--no-native'};if($NoWatch){$params+='--no-watch'}
$bootFolder=Join-Path $PSScriptRoot 'work\monitor_boot'
New-Item -ItemType Directory -Path $bootFolder -Force | Out-Null
$stdout=Join-Path $bootFolder "server_$Port.stdout.log"
$stderr=Join-Path $bootFolder "server_$Port.stderr.log"
$quotedParams=@('-u',('"'+(Join-Path $PSScriptRoot 'tools\monitor_server.py')+'"'),'--port',[string]$Port)
if($NoBrowser){$quotedParams+='--no-browser'};if($NoNative){$quotedParams+='--no-native'};if($NoWatch){$quotedParams+='--no-watch'}
$appProcess=Start-Process -FilePath $python -ArgumentList $quotedParams -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
for($attempt=0;$attempt -lt 100;$attempt++){
 try{$ready=Invoke-RestMethod -Uri ($url+'/api/app') -TimeoutSec 1;if($ready.app -eq 'LogGuard AI Realtime'){Write-Output "실시간 감시 프로그램을 열었습니다: $url";exit 0}}catch{}
 if($appProcess.HasExited){throw '실시간 감시 실행이 종료되었습니다. work\monitor_boot의 실행 로그를 확인하세요.'}
 Start-Sleep -Milliseconds 200
}
throw '프로그램 연결을 기다리는 중입니다. work\monitor_boot의 실행 로그를 확인하세요.'
