param([switch]$Run)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Test-Path -LiteralPath $projectPython)){throw 'setup.ps1로 Python 환경을 준비하세요.'}
if(-not $Run) {
    & $projectPython .\tools\v2_pipeline.py
    if($LASTEXITCODE -ne 0){throw 'v2 상태 확인에 실패했습니다.'}
    Write-Host '상태 확인만 했습니다. 실제 학습은 train_v2.ps1 -Run 으로 직접 시작하세요.'
    exit 0
}
New-Item -ItemType Directory -Path .\work\v2 -Force | Out-Null
$env:PYTHONUTF8='1'
& $projectPython -u .\tools\v2_pipeline.py --run-training
if($LASTEXITCODE -ne 0){throw 'v2 단계가 중단됐습니다. 원인을 확인한 뒤 같은 명령으로 체크포인트에서 재개하세요.'}
Write-Host 'v2 학습과 개발 평가가 끝났습니다. outputs\v2\metrics.csv 를 확인하세요. 기존 앱에는 자동 적용하지 않았습니다.'
