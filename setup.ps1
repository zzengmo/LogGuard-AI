param([string]$Python = '')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    if (-not $Python) {
        $bundledPython = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
        if (Test-Path -LiteralPath $bundledPython) { $Python = $bundledPython }
        else { $Python = 'python' }
    }
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 경로를 -Python 인수로 지정하세요.' }
}
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCommand) {
    & uv --cache-dir .uv-cache pip install --python $projectPython -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
} else {
    & $projectPython -m ensurepip --upgrade
    & $projectPython -m pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
}
if ($LASTEXITCODE -ne 0) { throw '의존성 설치에 실패했습니다. 인터넷 연결과 Python 버전을 확인하세요.' }
& $projectPython -m ipykernel install --prefix .venv --name logguard --display-name 'Python (LogGuard AI)'
Write-Output '설치 완료. VS Code에서 LogGuard_AI.ipynb를 열고 .venv Python 커널을 선택하세요.'
