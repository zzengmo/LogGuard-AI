param(
    [Parameter(Mandatory=$true)][string]$RequestPath
)
# 읽기 전용 수집기. 감사 정책이나 Sysmon 설치 상태를 변경하지 않는다.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$request = Get-Content -LiteralPath $RequestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$results = @()
foreach ($channel in $request.channels) {
    try {
        $info = Get-WinEvent -ListLog $channel -ErrorAction Stop
        if (-not $info.IsEnabled) { throw '채널이 비활성화되어 있습니다.' }
        $latest = Get-WinEvent -LogName $channel -MaxEvents 1 -ErrorAction SilentlyContinue
        $cursor = $request.cursors.PSObject.Properties[$channel]
        $recordId = if ($null -eq $cursor) { -1L } else { [long]$cursor.Value }
        $reset = ($null -ne $latest -and $recordId -gt [long]$latest.RecordId)
        if ($reset) { $recordId = -1L }
        $escapedUntil = [System.Security.SecurityElement]::Escape([string]$request.until)
        if ($recordId -lt 0) {
            $escapedStart = [System.Security.SecurityElement]::Escape([string]$request.since)
            $xpath = "*[System[TimeCreated[@SystemTime >= '$escapedStart' and @SystemTime <= '$escapedUntil']]]"
        } else {
            $xpath = "*[System[(EventRecordID > $recordId) and TimeCreated[@SystemTime <= '$escapedUntil']]]"
        }
        $readErrors = @()
        $records = @(Get-WinEvent -LogName $channel -FilterXPath $xpath -Oldest -MaxEvents ([int]$request.limit) -ErrorAction SilentlyContinue -ErrorVariable readErrors)
        $unexpected = @($readErrors | Where-Object { $_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*' })
        if ($unexpected.Count -gt 0) { throw ($unexpected[0].Exception.Message) }
        $xmlEvents = @($records | ForEach-Object { $_.ToXml() })
        $results += [ordered]@{channel=$channel; available=$true; error=$null; reset=$reset; latest_record=if($null -eq $latest){0}else{[long]$latest.RecordId}; events=$xmlEvents; truncated=($records.Count -ge [int]$request.limit)}
    } catch {
        $results += [ordered]@{channel=$channel; available=$false; error=$_.Exception.Message; reset=$false; latest_record=0; events=@(); truncated=$false}
    }
}
@{channels=$results} | ConvertTo-Json -Depth 8 -Compress
