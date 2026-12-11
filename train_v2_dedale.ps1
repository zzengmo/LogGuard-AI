param([switch]$Run, [switch]$CPU)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'setup.ps1로 Python 환경을 먼저 준비하세요.'
}
$oldUtf8 = $env:PYTHONUTF8
$oldCpu = $env:LOGGUARD_FORCE_CPU
try {
    $env:PYTHONUTF8 = '1'
    if ($CPU) { $env:LOGGUARD_FORCE_CPU = '1' }
    else { Remove-Item Env:LOGGUARD_FORCE_CPU -ErrorAction SilentlyContinue }
    if (-not $Run) {
        & $projectPython -u .\tools\run_v2_dedale.py
        if ($LASTEXITCODE -ne 0) { throw '입력 또는 동결 파일 확인에 실패했습니다. 위 사유를 확인하세요.' }
        Write-Host '상태 확인만 했습니다. 학습 시작: .\train_v2_dedale.ps1 -Run'
    }
    else {
        New-Item -ItemType Directory -Path .\outputs\v2_dedale_only -Force | Out-Null
        $runArgs = @('-u', '.\tools\run_v2_dedale.py', '--run-training')
        if ($CPU) { $runArgs += '--allow-cpu' }
        Write-Host 'DEDALE 전용: 입력 생성 -> 문맥 생성 -> NLP 3 epoch -> 보정/평가 -> v1 비교'
        Write-Host 'RulePilot 제외. 기존 v1/v2 및 현재 앱은 보존합니다.'
        & $projectPython @runArgs
        if ($LASTEXITCODE -ne 0) {
            throw '학습 단계가 중단됐습니다. 원인을 확인한 뒤 같은 명령으로 재개하세요. run_state.json에서 단계를 확인할 수 있습니다.'
        }
        Write-Host '완료: outputs\v2_dedale_only\v1_comparison.csv 를 확인하세요.'
        Write-Host '이번 명령은 DEDALE 내부 평가까지 수행합니다. 외부 성능 수치는 별도 검증이 필요합니다.'
    }
}
finally {
    $env:PYTHONUTF8 = $oldUtf8
    $env:LOGGUARD_FORCE_CPU = $oldCpu
}
