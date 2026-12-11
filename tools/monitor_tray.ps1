param([Parameter(Mandatory=$true)][string]$ConfigPath,[int]$ExitAfterSeconds=0)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$config=Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
if([string]$config.url -notmatch '^http://127\.0\.0\.1:[0-9]+$'){throw 'Invalid local URL'}
$apiHeaders=@{'X-LogGuard-Token'=[string]$config.token}
$script:lastNotice=0;$script:failures=0;$started=[DateTime]::UtcNow
function Send-Api([string]$Path,[hashtable]$Data=@{}) {
 $json=$Data | ConvertTo-Json -Depth 5 -Compress
 Invoke-RestMethod -Uri ($config.url+$Path) -Method Post -Headers $apiHeaders -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 3
}
function Open-Monitor {
 if($config.ui_mode -eq 'console'){
  $launcher='"'+[string]$config.launcher+'"'
  Start-Process -FilePath powershell.exe -WindowStyle Normal -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$launcher,'-Console','-Port',[string]$config.port)
 }else{
  $folder=Split-Path -LiteralPath ([string]$config.launcher)
  $window=Join-Path $folder 'LogGuard AI.exe'
  if(Test-Path -LiteralPath $window){
   Start-Process -FilePath $window -WorkingDirectory $folder -ArgumentList @('--port',[string]$config.port)
  }
 }
}
$icon=New-Object System.Windows.Forms.NotifyIcon
$icon.Icon=[Drawing.SystemIcons]::Shield;$icon.Text='LogGuard AI - 실시간 로그 감시';$icon.Visible=$true
$menu=New-Object System.Windows.Forms.ContextMenuStrip
$open=$menu.Items.Add('LogGuard AI 열기');$open.add_Click({Open-Monitor})
$pause=$menu.Items.Add('감시 일시정지');$pause.add_Click({try{Send-Api '/api/watch/stop' | Out-Null}catch{}})
$resume=$menu.Items.Add('감시 다시 시작');$resume.add_Click({try{Send-Api '/api/watch/start' | Out-Null}catch{}})
$quit=$menu.Items.Add('프로그램 종료');$quit.add_Click({try{Send-Api '/api/shutdown' | Out-Null}catch{};[Windows.Forms.Application]::Exit()})
$icon.ContextMenuStrip=$menu
$icon.add_MouseClick({
 param($sender,[Windows.Forms.MouseEventArgs]$eventArgs)
 if($eventArgs.Button -eq [Windows.Forms.MouseButtons]::Left){Open-Monitor}
})
$icon.add_BalloonTipClicked({Open-Monitor})
$icon.add_BalloonTipShown({if($script:lastNotice -gt 0){try{Send-Api '/api/notifications/receipt' @{id=$script:lastNotice;status='shown'} | Out-Null}catch{}}})
$timer=New-Object Windows.Forms.Timer;$timer.Interval=2000
$timer.add_Tick({
 try {
  if((Test-Path -LiteralPath ([string]$config.stop_file)) -or -not(Get-Process -Id ([int]$config.parent_pid) -ErrorAction SilentlyContinue)){[Windows.Forms.Application]::Exit();return}
  if($ExitAfterSeconds -gt 0 -and ([DateTime]::UtcNow-$started).TotalSeconds -ge $ExitAfterSeconds){[Windows.Forms.Application]::Exit();return}
  Send-Api '/api/native/ping' | Out-Null
  $next=Send-Api '/api/notifications/claim'
  if($null -ne $next.notification) {
   $notice=$next.notification;$script:lastNotice=[long]$notice.id
   $icon.ShowBalloonTip(10000,[string]$notice.title,[string]$notice.body,[Windows.Forms.ToolTipIcon]::Warning)
   Send-Api '/api/notifications/receipt' @{id=$script:lastNotice;status='submitted'} | Out-Null
  }
  $script:failures=0
 } catch {
  $script:failures+=1
  if($script:failures -ge 4){[Windows.Forms.Application]::Exit()}
 }
})
try {$timer.Start();[Windows.Forms.Application]::Run()}finally{$timer.Stop();$timer.Dispose();$icon.Visible=$false;$icon.Dispose();$menu.Dispose()}
