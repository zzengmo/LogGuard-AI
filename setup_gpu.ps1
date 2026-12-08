param([string]$Python = '')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not $Python) { $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $Python)) { throw '먼저 setup.ps1로 공통 환경을 준비하세요.' }
$env:PYTHONUTF8 = '1'
$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCommand) {
    & uv --cache-dir .uv-cache pip install --target .gpu-packages --no-deps 'torch==2.14.1+cu130' --index-url https://download.pytorch.org/whl/cu130
} else {
    & $Python -m ensurepip --upgrade
    & $Python -m pip install --target .gpu-packages --no-deps 'torch==2.14.1+cu130' --index-url https://download.pytorch.org/whl/cu130
}
if ($LASTEXITCODE -ne 0) { throw 'CUDA 패키지 설치에 실패했습니다. CPU 환경으로도 실행할 수 있습니다.' }
& $Python -c "import sys; sys.path.insert(0, 'tools'); import full_train; print('PyTorch:', full_train.torch.__version__); print('Device:', full_train.DEVICE)"
Write-Output 'GPU 준비 완료. 새 커널에서 노트북을 실행하세요. CPU 강제 실행은 LOGGUARD_FORCE_CPU=1 환경변수로 선택할 수 있습니다.'
