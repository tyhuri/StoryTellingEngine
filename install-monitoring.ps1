# Install a per-user, non-elevated 5-minute health monitor.
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Monitor = Join-Path $Root "monitor.ps1"
if (-not (Test-Path $Monitor)) { throw "monitor.ps1 not found." }
$TaskName = "StoryTellingEngine-HealthMonitor"
$PowerShell = Join-Path $PSHOME "powershell.exe"
$User = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Argument = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $Monitor + '"'
$Action = New-ScheduledTaskAction -Execute $PowerShell -Argument $Argument -WorkingDirectory $Root
$AtLogon = New-ScheduledTaskTrigger -AtLogOn -User $User
$Repeating = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
$Principal = New-ScheduledTaskPrincipal -UserId $User -LogonType Interactive -RunLevel Limited
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 4) -MultipleInstances IgnoreNew -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger @($AtLogon, $Repeating) -Principal $Principal -Settings $Settings -Description "Checks StoryTellingEngine and Rocky health every five minutes; recovers only the StoryTellingEngine and its named Cloudflare tunnel." -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Write-Host "Installed and started $TaskName for $User." -ForegroundColor Green
Write-Host "Monitor log: $(Join-Path $Root 'logs\monitor.log')"
Write-Host "Runs at sign-in and every five minutes while this Windows user is signed in."
