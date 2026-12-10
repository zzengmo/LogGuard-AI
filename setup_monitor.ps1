param([string]$Python='')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1';$env:LOGGUARD_FORCE_CPU='1'
$projectPython=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Test-Path -LiteralPath 'outputs\v2\models\nlp_context.pt')){throw '모델 포함 LogGuard_AI_realtime_app.zip을 먼저 압축 해제하세요.'}
if(Test-Path -LiteralPath $projectPython){
 & $projectPython tools\monitor_preflight.py 2>$null
 if($LASTEXITCODE -eq 0){Write-Host '기존 실행 환경과 저장 모델 확인 완료. 실시간감시 실행 파일을 여세요.';exit 0}
}
if(-not(Test-Path -LiteralPath $projectPython)){
 if($Python){& $Python -m venv .venv}
 elseif(Get-Command py -ErrorAction SilentlyContinue){& py -3.12 -m venv .venv}
 else {& python -m venv .venv}
 if($LASTEXITCODE -ne 0){throw 'Python 3.12를 설치하거나 -Python 인수로 실행 파일 경로를 지정하세요.'}
}
if(Get-Command uv -ErrorAction SilentlyContinue){
 & uv --cache-dir .uv-cache pip install --python $projectPython -r requirements-monitor.txt --torch-backend cpu
}else{
 & $projectPython -m ensurepip --upgrade
 if($LASTEXITCODE -ne 0){throw 'pip 준비에 실패했습니다.'}
 $common=Get-Content -LiteralPath requirements-monitor.txt | Where-Object {$_ -and $_ -notmatch '^torch=='}
 & $projectPython -m pip install --index-url https://pypi.org/simple @common
 if($LASTEXITCODE -ne 0){throw '일반 실행 패키지 설치에 실패했습니다.'}
 & $projectPython -m pip install --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple 'torch==2.15.0+cpu'
}
if($LASTEXITCODE -ne 0){throw '실행 패키지 설치에 실패했습니다. 네트워크와 Python 버전을 확인하세요.'}
& $projectPython tools\monitor_preflight.py
if($LASTEXITCODE -ne 0){throw '저장 모델 검증에 실패했습니다. 모델 포함 실행 ZIP의 원본 파일을 확인하세요.'}
Write-Host '설치 완료. LogGuard_AI_실시간감시.cmd를 실행하세요.'
