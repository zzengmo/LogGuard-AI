param(
    [string]$Plan = '',
    [switch]$Apply,
    [switch]$Restore
)
$ErrorActionPreference = 'Stop'
if ($Apply -and $Restore) { throw 'Choose Apply or Restore, not both.' }
$workspaceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')).TrimEnd('\')
if (-not $Plan) { $Plan = Join-Path $workspaceRoot 'outputs\cleanup\plan_20261214.json' }
$planFile = [IO.Path]::GetFullPath($Plan)
if (-not $planFile.StartsWith($workspaceRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The plan must be inside the workspace.'
}
$spec = Get-Content -LiteralPath $planFile -Raw -Encoding UTF8 | ConvertFrom-Json
if ($spec.workspace_root.TrimEnd('\') -ine $workspaceRoot) { throw 'Workspace identity mismatch.' }

function Resolve-InWorkspace([string]$Relative) {
    if ([IO.Path]::IsPathRooted($Relative)) { throw "Absolute item path rejected: $Relative" }
    $target = [IO.Path]::GetFullPath((Join-Path $workspaceRoot $Relative))
    if (-not $target.StartsWith($workspaceRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Item escapes workspace: $Relative"
    }
    $protectedRoots = @('.git','.venv','.gpu-packages','.agents','.codex','.aws')
    $first = $target.Substring($workspaceRoot.Length + 1).Split('\')[0]
    if ($protectedRoots -contains $first) { throw "Protected root rejected: $first" }
    return $target
}

$archiveRoot = Resolve-InWorkspace $spec.archive_root
$journalFile = Join-Path $archiveRoot 'move_journal.json'
$ops = @()
foreach ($item in $spec.moves) {
    $active = Resolve-InWorkspace $item.source
    $archived = Resolve-InWorkspace $item.destination
    if (-not $archived.StartsWith($archiveRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Archive destination is outside the intended archive: $archived"
    }
    $source = if ($Restore) { $archived } else { $active }
    $destination = if ($Restore) { $active } else { $archived }
    $sourceExists = Test-Path -LiteralPath $source
    $destinationExists = Test-Path -LiteralPath $destination
    if ($sourceExists -and $destinationExists) { throw "Refusing to overwrite an existing destination: $destination" }
    if (-not $sourceExists -and -not $destinationExists) { throw "Both item paths are missing: $source" }
    if ($sourceExists) {
        $entry = Get-Item -LiteralPath $source -Force
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point rejected: $source" }
    }
    $ops += [pscustomobject]@{source=$source;destination=$destination;relative=$item.source;pending=$sourceExists}
}
if (-not ($Apply -or $Restore)) {
    $ops | Select-Object relative,pending
    Write-Output 'Preview only. Use -Apply for reversible moves or -Restore to move archived items back.'
    exit 0
}

New-Item -ItemType Directory -Path $archiveRoot -Force | Out-Null
$records = @()
if (Test-Path -LiteralPath $journalFile) {
    $previous = Get-Content -LiteralPath $journalFile -Raw -Encoding UTF8 | ConvertFrom-Json
    $records = @($previous.records)
}
function Save-Journal([string]$State) {
    $journal = [ordered]@{
        workspace_root=$workspaceRoot
        plan=$planFile
        mode=$(if ($Restore) {'restore'} else {'archive'})
        state=$State
        records=$script:records
        permanent_deletions=0
    }
    $journal | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $journalFile -Encoding UTF8
}
Save-Journal 'in_progress'
foreach ($op in $ops) {
    if (-not $op.pending) { continue }
    $parent = Split-Path -Parent $op.destination
    # Both resolved absolute paths were checked against the workspace and archive above.
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    try {
        Move-Item -LiteralPath $op.source -Destination $op.destination -ErrorAction Stop
        $script:records += [pscustomobject]@{source=$op.source;destination=$op.destination;state='moved'}
        Save-Journal 'in_progress'
    } catch {
        $script:records += [pscustomobject]@{source=$op.source;destination=$op.destination;state='failed';error=$_.Exception.Message}
        Save-Journal 'interrupted'
        throw
    }
}
Save-Journal 'complete'
Write-Output ("Completed {0} moves; permanent deletions: 0; journal: {1}" -f @($ops | Where-Object pending).Count,$journalFile)
