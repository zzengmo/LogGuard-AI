param([int]$Port = 8765, [ValidateSet('auto','v1','v2')][string]$Model = 'auto')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) { throw 'setup.ps1로 실행 환경을 먼저 설치하세요.' }
if (-not (Test-Path -LiteralPath '.\outputs\release\operational_policy.json')) {
    throw '운영 정책이 없습니다. .venv\Scripts\python.exe tools\full_operational.py 를 실행하세요.'
}
Write-Host "LogGuard AI: http://127.0.0.1:$Port"
& $projectPython .\tools\full_dashboard.py --port $Port --model $Model
if ($LASTEXITCODE -ne 0) { throw '대시보드가 오류로 종료되었습니다.' }
