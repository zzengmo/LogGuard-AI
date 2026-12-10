param()
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pptPath = Join-Path $projectRoot 'output\ppt\LogGuard_AI_개요_발표자료.pptx'
$pdfPath = Join-Path $projectRoot 'output\ppt\LogGuard_AI_개요_미리보기.pdf'
$renderPath = Join-Path $projectRoot 'work\ppt_overview\final'
New-Item -ItemType Directory -Path $renderPath -Force | Out-Null
$pptApp = $null
$pptDeck = $null
$existingPresentationCount = 0
try {
    $pptApp = New-Object -ComObject PowerPoint.Application
    $existingPresentationCount = $pptApp.Presentations.Count
    $pptDeck = $pptApp.Presentations.Open($pptPath, -1, 0, 0)
    $pptDeck.Export($renderPath, 'PNG', 1600, 900)
    $pptDeck.SaveAs($pdfPath, 32)
    $overflows = @()
    $slides = @()
    foreach ($slide in $pptDeck.Slides) {
        $texts = @()
        foreach ($item in $slide.Shapes) {
            if ($item.HasTextFrame -ne 0 -and $item.TextFrame.HasText -ne 0) {
                $value = $item.TextFrame.TextRange.Text
                $texts += $value
                $height = $item.TextFrame2.TextRange.BoundHeight
                $width = $item.TextFrame2.TextRange.BoundWidth
                $availableHeight = $item.Height - $item.TextFrame2.MarginTop - $item.TextFrame2.MarginBottom
                $availableWidth = $item.Width - $item.TextFrame2.MarginLeft - $item.TextFrame2.MarginRight
                if ($height -gt $availableHeight + 1.5 -or $width -gt $availableWidth + 2.5) {
                    $overflows += [ordered]@{ slide=$slide.SlideIndex; shape=$item.Name; text=$value; bound_height=$height; available_height=$availableHeight; bound_width=$width; available_width=$availableWidth }
                }
            }
        }
        $slides += [ordered]@{ slide=$slide.SlideIndex; text=$texts }
    }
    $qa = [ordered]@{
        rendering_engine='Microsoft PowerPoint'; slide_count=$pptDeck.Slides.Count;
        native_text_overflows=$overflows; slides=$slides;
        source_opened_read_only=$true; training_performed=$false; visually_reviewed=$false
    }
    $qa | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $projectRoot 'output\ppt\powerpoint_render_validation.json') -Encoding UTF8
    Copy-Item -LiteralPath (Join-Path $renderPath 'Slide8.PNG') -Destination (Join-Path $projectRoot 'output\ppt\LogGuard_AI_사용기술.png')
    Write-Output "PowerPoint rendered $($pptDeck.Slides.Count) slides; native text overflow findings: $($overflows.Count)"
} finally {
    if ($null -ne $pptDeck) { $pptDeck.Close() }
    if ($null -ne $pptApp -and $existingPresentationCount -eq 0) { $pptApp.Quit() }
}
