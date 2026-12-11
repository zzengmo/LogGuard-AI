param(
 [ValidateRange(1,65535)][int]$Port=8766,
 [switch]$NoNative,[switch]$NoWatch,[switch]$Background,[switch]$NoBrowser,
 [switch]$Web,[switch]$Console
)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$env:LOGGUARD_FORCE_CPU='1'

if($Web -and $Console){throw '웹 모드와 콘솔 모드는 동시에 지정할 수 없습니다.'}
if($Web){
 $webArgs=@{Port=$Port;NoNative=$NoNative;NoWatch=$NoWatch;NoBrowser=($NoBrowser -or $Background)}
 & (Join-Path $PSScriptRoot 'run_monitor_web.ps1') @webArgs
 exit $LASTEXITCODE
}

$window=Join-Path $PSScriptRoot 'LogGuard AI.exe'
if(-not($Background -or $NoBrowser -or $Console -or $NoNative -or $NoWatch)){
 if(-not(Test-Path -LiteralPath $window)){throw 'LogGuard AI.exe를 찾을 수 없습니다.'}
 Start-Process -FilePath $window -ArgumentList @('--port',[string]$Port) -WorkingDirectory $PSScriptRoot
 exit 0
}

$url="http://127.0.0.1:$Port/api/app"
function Get-RunningMonitor {
 try {
  $state=Invoke-RestMethod -Uri $url -TimeoutSec 1 -ErrorAction Stop
  return ($state.app -eq 'LogGuard AI Realtime')
 } catch { return $false }
}

$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Get-RunningMonitor)){
 if(-not(Test-Path -LiteralPath $python)){throw 'Python 실행 환경이 없습니다. LogGuard_AI_설치.cmd를 먼저 실행하세요.'}
 $bootFolder=Join-Path $PSScriptRoot 'work\monitor_boot'
 New-Item -ItemType Directory -Path $bootFolder -Force | Out-Null
 $stdout=Join-Path $bootFolder "server_$Port.stdout.log"
 $stderr=Join-Path $bootFolder "server_$Port.stderr.log"
 $scriptPath='"'+(Join-Path $PSScriptRoot 'tools\monitor_server.py')+'"'
 $mode=if($Console){'--console'}else{'--desktop'}
 $arguments=@('-u',$scriptPath,'--port',[string]$Port,$mode,'--no-browser')
 if($NoNative){$arguments+='--no-native'}
 if($NoWatch){$arguments+='--no-watch'}
 $worker=Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
 $running=$false
 $timer=[Diagnostics.Stopwatch]::StartNew()
 while($timer.Elapsed.TotalSeconds -lt 35){
  if(Get-RunningMonitor){$running=$true;break}
  if($worker.HasExited){break}
  Start-Sleep -Milliseconds 200
 }
 if(-not $running){throw '감시 서비스가 시작되지 않았습니다. work\monitor_boot의 실행 로그를 확인하세요.'}
}

if($Background -or $NoBrowser){exit 0}
if($Console){
 if(-not(Test-Path -LiteralPath $python)){throw 'Python 실행 환경이 없습니다. LogGuard_AI_설치.cmd를 먼저 실행하세요.'}
 & $python -u (Join-Path $PSScriptRoot 'tools\monitor_console.py') --port $Port
 exit $LASTEXITCODE
}
if(-not(Test-Path -LiteralPath $window)){throw 'LogGuard AI.exe를 찾을 수 없습니다.'}
Start-Process -FilePath $window -ArgumentList @('--port',[string]$Port) -WorkingDirectory $PSScriptRoot

