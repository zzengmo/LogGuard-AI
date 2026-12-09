param([switch]$DedaleAudit)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$projectPython=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not(Test-Path -LiteralPath $projectPython)){throw 'Run setup.ps1 first.'}
$stages=@('fetch_posttrain_external.py','posttrain_prepare_external.py','posttrain_external.py')
if($DedaleAudit){$stages+=@('posttrain_diagnose.py','posttrain_fp_audit.py')}
foreach($stage in $stages){
    & $projectPython (Join-Path 'tools' $stage)
    if($LASTEXITCODE -ne 0){throw "Validation failed: $stage"}
}
Write-Output 'Saved-model validation finished. No model training was started.'
