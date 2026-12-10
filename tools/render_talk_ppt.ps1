param()
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$draftPath = Join-Path $projectRoot 'work\ppt_talk\LogGuard_AI_talk_draft.pptx'
$pptPath = Join-Path $projectRoot 'output\ppt\LogGuard_AI_20분_4인_발표.pptx'
$pdfPath = Join-Path $projectRoot 'output\ppt\LogGuard_AI_20분_4인_미리보기.pdf'
$renderPath = Join-Path $projectRoot 'work\ppt_talk\rendered'
$fonts = @(
    (Join-Path $projectRoot 'work\ppt_talk\fonts\Pretendard-Regular.ttf'),
    (Join-Path $projectRoot 'work\ppt_talk\fonts\Pretendard-Bold.ttf')
)
New-Item -ItemType Directory -Path $renderPath -Force | Out-Null
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class LogGuardTalkFont {
    [DllImport("gdi32.dll", CharSet=CharSet.Unicode)]
    public static extern int AddFontResourceEx(string p, uint f, IntPtr z);
    [DllImport("gdi32.dll", CharSet=CharSet.Unicode)]
    public static extern bool RemoveFontResourceEx(string p, uint f, IntPtr z);
    [DllImport("user32.dll", CharSet=CharSet.Auto)]
    public static extern IntPtr SendMessageTimeout(IntPtr w, uint m, IntPtr a, IntPtr b, uint f, uint t, out IntPtr r);
}
'@
$registeredFonts = @()
$pptApp = $null
$pptDeck = $null
$existingPresentationCount = 0
try {
    foreach ($font in $fonts) {
        $added = [LogGuardTalkFont]::AddFontResourceEx($font,0,[IntPtr]::Zero)
        if ($added -eq 0) { throw "Unable to register presentation font: $font" }
        $registeredFonts += $font
    }
    $messageResult=[IntPtr]::Zero
    [LogGuardTalkFont]::SendMessageTimeout([IntPtr]0xffff,0x1D,[IntPtr]::Zero,[IntPtr]::Zero,2,1000,[ref]$messageResult) | Out-Null
    $pptApp = New-Object -ComObject PowerPoint.Application
    $existingPresentationCount = $pptApp.Presentations.Count
    $pptDeck = $pptApp.Presentations.Open($draftPath, -1, 0, 0)
    # Separate destination: the source is opened read-only. Embed allowed TrueType fonts.
    $pptDeck.SaveAs($pptPath,24,-1)
    $pptDeck.Export($renderPath,'PNG',1600,900)
    $pptDeck.SaveAs($pdfPath,32)
    $overflows = @()
    foreach ($slide in $pptDeck.Slides) {
        foreach ($item in $slide.Shapes) {
            if ($item.HasTextFrame -ne 0 -and $item.TextFrame.HasText -ne 0) {
                $height = $item.TextFrame2.TextRange.BoundHeight
                $width = $item.TextFrame2.TextRange.BoundWidth
                $availableHeight = $item.Height - $item.TextFrame2.MarginTop - $item.TextFrame2.MarginBottom
                $availableWidth = $item.Width - $item.TextFrame2.MarginLeft - $item.TextFrame2.MarginRight
                if ($height -gt $availableHeight + 1.5 -or $width -gt $availableWidth + 2.5) {
                    $overflows += [ordered]@{
                        slide=$slide.SlideIndex; shape=$item.Name; text=$item.TextFrame.TextRange.Text;
                        bound_height=$height; available_height=$availableHeight;
                        bound_width=$width; available_width=$availableWidth
                    }
                }
            }
        }
    }
    $qa = [ordered]@{
        rendering_engine='Microsoft PowerPoint'; slide_count=$pptDeck.Slides.Count;
        native_text_overflows=$overflows; source_opened_read_only=$true;
        fonts_embedded_requested=$true; font_family='Pretendard';
        training_performed=$false; inference_during_export=$false; visually_reviewed=$false
    }
    $qa | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $projectRoot 'output\ppt\talk_powerpoint_validation.json') -Encoding UTF8
    Write-Output "Talk: $($pptDeck.Slides.Count) slides; native text overflow findings: $($overflows.Count)"
} finally {
    if ($null -ne $pptDeck) { $pptDeck.Close() }
    if ($null -ne $pptApp -and $existingPresentationCount -eq 0) { $pptApp.Quit() }
    foreach ($font in $registeredFonts) { [LogGuardTalkFont]::RemoveFontResourceEx($font,0,[IntPtr]::Zero) | Out-Null }
}
