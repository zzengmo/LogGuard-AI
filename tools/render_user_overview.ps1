param([Parameter(Mandatory=$true)][string]$SourcePath,[Parameter(Mandatory=$true)][string]$OutputFolder,[switch]$ValidateAll)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Path $OutputFolder -Force | Out-Null
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class UserOverviewFonts {
 [DllImport("gdi32.dll",CharSet=CharSet.Unicode)] public static extern int AddFontResourceEx(string p,uint f,IntPtr z);
 [DllImport("gdi32.dll",CharSet=CharSet.Unicode)] public static extern bool RemoveFontResourceEx(string p,uint f,IntPtr z);
}
'@
$registered=@();$app=$null;$deck=$null;$existing=0
try{
 foreach($fontName in @('Pretendard-Regular.ttf','Pretendard-Bold.ttf')){
  $font=Join-Path $projectRoot "work\ppt_talk\fonts\$fontName"
  if(Test-Path -LiteralPath $font){
   if([UserOverviewFonts]::AddFontResourceEx($font,0,[IntPtr]::Zero) -gt 0){$registered+=$font}
  }
 }
 $app=New-Object -ComObject PowerPoint.Application
 $existing=$app.Presentations.Count
 $deck=$app.Presentations.Open($SourcePath,-1,0,0)
 $deck.Export($OutputFolder,'PNG',1600,900)
 $deck.SaveAs((Join-Path $OutputFolder 'preview.pdf'),32)
 $overflows=@()
 foreach($slide in $deck.Slides){
  if(-not $ValidateAll -and ($slide.SlideIndex -lt 3 -or $slide.SlideIndex -gt 6)){continue}
  foreach($item in $slide.Shapes){
   if($item.HasTextFrame -ne 0 -and $item.TextFrame.HasText -ne 0){
    $bh=$item.TextFrame2.TextRange.BoundHeight;$bw=$item.TextFrame2.TextRange.BoundWidth
    $ah=$item.Height-$item.TextFrame2.MarginTop-$item.TextFrame2.MarginBottom
    $aw=$item.Width-$item.TextFrame2.MarginLeft-$item.TextFrame2.MarginRight
    if($bh -gt $ah+1.5 -or $bw -gt $aw+2.5){$overflows+=[ordered]@{slide=$slide.SlideIndex;name=$item.Name;text=$item.TextFrame.TextRange.Text;bound_height=$bh;available_height=$ah;bound_width=$bw;available_width=$aw}}
   }
  }
 }
 [ordered]@{engine='Microsoft PowerPoint';slide_count=$deck.Slides.Count;source_read_only=$true;native_text_overflows=$overflows;visually_reviewed=$false} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $OutputFolder 'native_validation.json') -Encoding UTF8
 Write-Output "Rendered $($deck.Slides.Count) slides; text overflow findings: $($overflows.Count)"
}finally{
 if($null -ne $deck){$deck.Close()}
 if($null -ne $app -and $existing -eq 0){$app.Quit()}
 foreach($font in $registered){[UserOverviewFonts]::RemoveFontResourceEx($font,0,[IntPtr]::Zero) | Out-Null}
}
