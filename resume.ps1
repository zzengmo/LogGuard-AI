param([switch]$Run, [switch]$Rebuild)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    if ($Run) { throw 'Run setup.ps1 first. See HANDOFF.md.' }
    $projectPython = 'python'
}
& $projectPython tools/project_status.py
if ($LASTEXITCODE -ne 0) { throw 'Status check failed.' }
if (-not $Run) { Write-Output 'Status only. To resume explicitly: ./resume.ps1 -Run'; return }
$requiredInputs = @('system_logs_winlogbeat.zip','system_logs_labels.zip','train-process_uber_summary.parquet','test-process_uber_summary.parquet')
foreach ($inputName in $requiredInputs) {
    if (-not (Test-Path -LiteralPath $inputName)) { throw "Missing $inputName. See tools/download_data.py and HANDOFF.md." }
}
& $projectPython tools/project_status.py --verify-data --restore-data-times
if ($LASTEXITCODE -ne 0) { throw 'Data verification failed.' }
if (-not $Rebuild -and -not (Test-Path -LiteralPath 'work/full/prepared_manifest.json')) {
    throw 'Restore the state bundle first, or use -Run -Rebuild to regenerate from all source data.'
}
$stages = @()
if ($Rebuild) { $stages += @('full_extract.py','full_prepare.py') }
$stages += @('full_features.py','full_train.py','full_evaluate.py','full_acme.py','full_validate.py','finalize_full_project.py')
foreach ($stage in $stages) {
    Write-Output "Running $stage"
    & $projectPython (Join-Path 'tools' $stage)
    if ($LASTEXITCODE -ne 0) { throw "Stage failed: $stage. The next stage was not started." }
}
Write-Output 'Execution finished. Review the actual metrics and visually inspect the PDF before calling the project complete.'
