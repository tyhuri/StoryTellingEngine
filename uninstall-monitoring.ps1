$ErrorActionPreference = "Stop"
$TaskName = "StoryTellingEngine-HealthMonitor"
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task) {
    if ($task.State -eq "Running") { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Removed $TaskName." -ForegroundColor Green
} else {
    Write-Host "$TaskName is not installed."
}
Write-Host "Application processes and the Cloudflare tunnel were not changed."
