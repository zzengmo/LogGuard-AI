param([Parameter(Mandatory=$true)][string]$RequestPath)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$request=Get-Content -LiteralPath $RequestPath -Raw -Encoding UTF8 | ConvertFrom-Json
# Read event XML only. Never execute content from downloaded logs.
Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Diagnostics.Eventing.Reader;
public static class LogGuardEvtxReader {
    public static long Read(string input, string output) {
        long count=0;
        var query=new EventLogQuery(input,PathType.FilePath);
        query.ReverseDirection=false;
        using(var reader=new EventLogReader(query))
        using(var writer=new StreamWriter(output,false,new UTF8Encoding(false))) {
            EventRecord record;
            while((record=reader.ReadEvent())!=null) {
                using(record) {
                    writer.WriteLine(Convert.ToBase64String(Encoding.UTF8.GetBytes(record.ToXml())));
                    count++;
                }
            }
        }
        return count;
    }
}
'@
$results=@()
foreach($item in $request.files) {
    $temporary=$item.output+'.partial'
    $count=[LogGuardEvtxReader]::Read([string]$item.input,[string]$temporary)
    Move-Item -LiteralPath $temporary -Destination $item.output -Force
    $results+=@{file=$item.name;rows=$count}
}
@{files=$results} | ConvertTo-Json -Depth 4 -Compress
