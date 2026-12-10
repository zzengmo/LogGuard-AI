param()
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$stem='LogGuard_AI_EDA_컬럼_품질_상세'
$draftPath=Join-Path $projectRoot 'work\ppt_eda\eda_draft.pptx'
$pptPath=Join-Path $projectRoot "output\ppt\$stem.pptx"
$pdfPath=Join-Path $projectRoot "output\ppt\$stem.pdf"
$renderPath=Join-Path $projectRoot 'work\ppt_eda\rendered'
$fonts=@((Join-Path $projectRoot 'work\ppt_talk\fonts\Pretendard-Regular.ttf'),(Join-Path $projectRoot 'work\ppt_talk\fonts\Pretendard-Bold.ttf'))
New-Item -ItemType Directory -Path $renderPath -Force | Out-Null
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class LogGuardEDAFont {
 [DllImport("gdi32.dll",CharSet=CharSet.Unicode)] public static extern int AddFontResourceEx(string p,uint f,IntPtr z);
 [DllImport("gdi32.dll",CharSet=CharSet.Unicode)] public static extern bool RemoveFontResourceEx(string p,uint f,IntPtr z);
 [DllImport("user32.dll",CharSet=CharSet.Auto)] public static extern IntPtr SendMessageTimeout(IntPtr w,uint m,IntPtr a,IntPtr b,uint f,uint t,out IntPtr r);
}
'@
$registered=@();$pptApp=$null;$deck=$null;$existing=0
try {
 foreach($font in $fonts) {
  if([LogGuardEDAFont]::AddFontResourceEx($font,0,[IntPtr]::Zero) -eq 0) {throw "Font registration failed: $font"}
  $registered += $font
 }
 $result=[IntPtr]::Zero
 [LogGuardEDAFont]::SendMessageTimeout([IntPtr]0xffff,0x1D,[IntPtr]::Zero,[IntPtr]::Zero,2,1000,[ref]$result) | Out-Null
 $pptApp=New-Object -ComObject PowerPoint.Application
 $existing=$pptApp.Presentations.Count
 $deck=$pptApp.Presentations.Open($draftPath,-1,0,0)
 $deck.SaveAs($pptPath,24,-1)
 $deck.Export($renderPath,'PNG',1600,900)
 $deck.SaveAs($pdfPath,32)
 $overflows=@()
 foreach($slide in $deck.Slides) {
  foreach($item in $slide.Shapes) {
   if($item.HasTextFrame -ne 0 -and $item.TextFrame.HasText -ne 0) {
    $height=$item.TextFrame2.TextRange.BoundHeight;$width=$item.TextFrame2.TextRange.BoundWidth
    $ah=$item.Height-$item.TextFrame2.MarginTop-$item.TextFrame2.MarginBottom
    $aw=$item.Width-$item.TextFrame2.MarginLeft-$item.TextFrame2.MarginRight
    if($height -gt $ah+1.5 -or $width -gt $aw+2.5) {
     $overflows += [ordered]@{slide=$slide.SlideIndex;text=$item.TextFrame.TextRange.Text;bound_height=$height;available_height=$ah;bound_width=$width;available_width=$aw}
    }
   }
  }
 }
 [ordered]@{engine='Microsoft PowerPoint';slides=$deck.Slides.Count;native_text_overflows=$overflows;font_embedding_requested=$true;visually_reviewed=$false;training_performed=$false} | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $projectRoot 'output\ppt\eda_native_validation.json') -Encoding UTF8
 Write-Output "EDA : $($deck.Slides.Count) slides; text overflow findings: $($overflows.Count)"
} finally {
 if($null -ne $deck) {$deck.Close()}
 if($null -ne $pptApp -and $existing -eq 0) {$pptApp.Quit()}
 foreach($font in $registered) {[LogGuardEDAFont]::RemoveFontResourceEx($font,0,[IntPtr]::Zero) | Out-Null}
}
