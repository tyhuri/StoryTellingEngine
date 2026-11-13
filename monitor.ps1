# StoryTellingEngine + Rocky health monitor and conservative recovery.
# Runs unattended from Task Scheduler. It never kills an unknown process.
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
$Root = $PSScriptRoot
$LogDir = Join-Path $Root "logs"
$LogFile = Join-Path $LogDir "monitor.log"
$StateFile = Join-Path $LogDir "monitor-state.json"
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Port = 8787
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

function Write-MonitorLog([string]$Level, [string]$Message) {
    try {
        if (Test-Path $LogFile) {
            if ((Get-Item $LogFile).Length -gt 2MB) {
                $archive = Join-Path $LogDir "monitor.previous.log"
                Remove-Item $archive -Force -ErrorAction SilentlyContinue
                Move-Item $LogFile $archive -Force
            }
        }
        $line = "{0} [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message
        Add-Content -Path $LogFile -Value $line -Encoding UTF8
    } catch {}
}

function Read-MonitorState {
    if (-not (Test-Path $StateFile)) {
        return [pscustomobject]@{ story_failures = 0; last_story_ok = $null }
    }
    try {
        $loaded = Get-Content $StateFile -Raw | ConvertFrom-Json
        if ($null -eq $loaded -or $null -eq $loaded.story_failures) {
            return [pscustomobject]@{ story_failures = 0; last_story_ok = $null }
        }
        return $loaded
    } catch {
        return [pscustomobject]@{ story_failures = 0; last_story_ok = $null }
    }
}
function Save-MonitorState($State) {
    try { $State | ConvertTo-Json | Set-Content -Path $StateFile -Encoding UTF8 } catch {}
}

function Get-LocalEnvValue([string]$Name) {
    $envPath = Join-Path $Root ".env"
    if (-not (Test-Path $envPath)) { return "" }
    foreach ($line in Get-Content $envPath) {
        if ($line -match "^\s*$([regex]::Escape($Name))\s*=\s*(.*)$") {
            return $Matches[1].Trim().Trim('"').Trim("'")
        }
    }
    return ""
}

function Send-MonitorAlert([string]$Title, [string]$Message) {
    $topic = Get-LocalEnvValue "NTFY_TOPIC"
    if ($topic -notmatch "^[A-Za-z0-9_-]{1,128}$") {
        Write-MonitorLog "INFO" "Push notification not configured; set NTFY_TOPIC in the local .env to enable alerts."
        return
    }
    $server = Get-LocalEnvValue "NTFY_SERVER"
    if (-not $server) { $server = "https://ntfy.sh" }
    if ($server -notmatch "^https://[A-Za-z0-9.-]+(?::\d+)?$") {
        Write-MonitorLog "WARN" "Push notification skipped: NTFY_SERVER must be an HTTPS origin."
        return
    }
    try {
        $uri = $server.TrimEnd("/") + "/" + $topic
        $body = [System.Text.Encoding]::UTF8.GetBytes($Message)
        Invoke-RestMethod -Uri $uri -Method Post -Body $body -ContentType "text/plain; charset=utf-8" -Headers @{ Title = $Title; Priority = "high" } -TimeoutSec 8 | Out-Null
        Write-MonitorLog "ALERT" "Push notification sent: $Title"
    } catch {
        Write-MonitorLog "WARN" "Push notification failed: $($_.Exception.Message)"
    }
}

function Set-MonitorAlert($State, [string]$Key, [bool]$Failed, [string]$Title, [string]$Message) {
    $property = $State.PSObject.Properties[$Key]
    $wasFailed = if ($property) { [bool]$property.Value } else { $false }
    if ($Failed -and -not $wasFailed) {
        Send-MonitorAlert $Title $Message
    } elseif (-not $Failed -and $wasFailed) {
        Send-MonitorAlert ($Title + " recovered") ($Message + " The service is responding again.")
    }
    if ($property) { $State.$Key = $Failed }
    else { $State | Add-Member -NotePropertyName $Key -NotePropertyValue $Failed -Force }
}

function Test-Http([string]$Url, [int]$Timeout = 5) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec $Timeout
        return [int]$r.StatusCode -ge 200 -and [int]$r.StatusCode -lt 300
    } catch { return $false }
}

function Start-StoryEngine {
    if (-not (Test-Path $Python)) {
        Write-MonitorLog "ERROR" "Cannot recover StoryTellingEngine: virtual environment Python missing at $Python"
        return $false
    }
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($listeners.Count -gt 0) {
        Write-MonitorLog "WARN" "Port $Port is occupied; refusing to launch a second StoryTellingEngine process."
        return $false
    }
    $stdout = Join-Path $LogDir "storyengine-monitor.stdout.log"
    $stderr = Join-Path $LogDir "storyengine-monitor.stderr.log"
    $env:COQUI_TOS_AGREED = "1"
    $env:STORY_MODEL = "qwen3:8b"
    try {
        $p = Start-Process -FilePath $Python -ArgumentList @(
            "-X", "utf8", "-u", "-m", "uvicorn", "app:app",
            "--host", "0.0.0.0", "--port", "$Port", "--no-proxy-headers"
        ) -WorkingDirectory $Root -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
        Write-MonitorLog "RECOVERY" "Started StoryTellingEngine using virtualenv Python; PID $($p.Id)."
        return $true
    } catch {
        Write-MonitorLog "ERROR" "StoryTellingEngine launch failed: $($_.Exception.Message)"
        return $false
    }
}

Write-MonitorLog "INFO" "Health check started."
$state = Read-MonitorState

# StoryTellingEngine: restart only a known uvicorn app:app process after three
# consecutive failed health probes. Never terminate an unrelated port owner.
if (Test-Http "http://127.0.0.1:$Port/health" 8) {
    if ([int]$state.story_failures -gt 0) {
        Write-MonitorLog "RECOVERED" "StoryTellingEngine health endpoint is responding again."
    }
    $state.story_failures = 0
    $state.last_story_ok = (Get-Date).ToString("o")
    Set-MonitorAlert $state "story_alert_active" $false "StoryTellingEngine" "The StoryTellingEngine health probe failed on port $Port."
    Write-MonitorLog "OK" "StoryTellingEngine :$Port healthy."
} else {
    $state.story_failures = [int]$state.story_failures + 1
    Set-MonitorAlert $state "story_alert_active" $true "StoryTellingEngine offline" "The StoryTellingEngine health probe failed on port $Port. Automatic recovery is being attempted."
    Write-MonitorLog "WARN" "StoryTellingEngine health probe failed ($($state.story_failures)/3)."
    $currentListeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($currentListeners.Count -eq 0 -or $state.story_failures -ge 3) {
        $listeners = $currentListeners
        if ($listeners.Count -eq 0) {
            if (Start-StoryEngine) { $state.story_failures = 0 }
        } else {
            $ownerIds = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
            $owned = @()
            foreach ($ownerId in $ownerIds) {
                $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$ownerId" -ErrorAction SilentlyContinue
                if ($proc -and $proc.CommandLine -match "uvicorn(\.exe)?\s+app:app| -m uvicorn app:app") {
                    $owned += $proc
                }
            }
            if ($owned.Count -eq $ownerIds.Count -and $owned.Count -gt 0) {
                foreach ($proc in $owned) {
                    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
                }
                Start-Sleep -Seconds 2
                if (Start-StoryEngine) { $state.story_failures = 0 }
                Write-MonitorLog "RECOVERY" "Restarted unresponsive StoryTellingEngine uvicorn process(es)."
            } else {
                Write-MonitorLog "ERROR" "Port $Port is occupied by an unknown process; no process was terminated."
            }
        }
    }
}

# Named Cloudflare tunnel: start its existing task if its process or task stopped.
try {
    $task = Get-ScheduledTask -TaskName "StoryTellingEngine-CloudflareTunnel" -ErrorAction Stop
    $named = @(Get-CimInstance Win32_Process -Filter "name='cloudflared.exe'" |
        Where-Object { $_.CommandLine -like "*tunnel run storytelling-engine*" })
    if ($task.State -ne "Running" -or $named.Count -eq 0) {
        if ($task.State -eq "Running") {
            Stop-ScheduledTask -TaskName $task.TaskName -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
        } else {
            foreach ($proc in $named) {
                Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
            }
            Start-Sleep -Seconds 1
        }
        Start-ScheduledTask -TaskName $task.TaskName -ErrorAction Stop
        Start-Sleep -Seconds 2
        $task = Get-ScheduledTask -TaskName "StoryTellingEngine-CloudflareTunnel"
        $named = @(Get-CimInstance Win32_Process -Filter "name='cloudflared.exe'" |
            Where-Object { $_.CommandLine -like "*tunnel run storytelling-engine*" })
        $tunnelOk = ($task.State -eq "Running" -and $named.Count -gt 0)
        Set-MonitorAlert $state "tunnel_alert_active" (-not $tunnelOk) "Cloudflare tunnel offline" "The named StoryTellingEngine Cloudflare tunnel is not running."
        Write-MonitorLog "RECOVERY" "Requested start of the existing named Cloudflare tunnel task; healthy=$tunnelOk."
    } else {
        Set-MonitorAlert $state "tunnel_alert_active" $false "Cloudflare tunnel" "The named StoryTellingEngine Cloudflare tunnel is not running."
        Write-MonitorLog "OK" "Named Cloudflare tunnel running (PID $($named[0].ProcessId))."
    }
} catch {
    Set-MonitorAlert $state "tunnel_alert_active" $true "Cloudflare tunnel check failed" ("Named Cloudflare tunnel task check failed: " + $_.Exception.Message)
    Write-MonitorLog "ERROR" "Named Cloudflare tunnel task check failed: $($_.Exception.Message)"
}

# Rocky is monitored but not restarted: its dashboard and phone companion have
# separate launch flows and must not be duplicated by this StoryTellingEngine task.
if (Test-Http "http://127.0.0.1:8766/" 5) {
    Set-MonitorAlert $state "rocky_dashboard_alert_active" $false "Rocky dashboard" "Rocky dashboard port 8766 is not responding."
    Write-MonitorLog "OK" "Rocky dashboard :8766 healthy."
} else {
    Set-MonitorAlert $state "rocky_dashboard_alert_active" $true "Rocky dashboard offline" "Rocky dashboard port 8766 is not responding. It was left untouched."
    Write-MonitorLog "WARN" "Rocky dashboard :8766 is not responding; left untouched."
}
try {
    $curl = Get-Command curl.exe -ErrorAction Stop
    $code = & $curl.Source -k -sS -o NUL -w "%{http_code}" --max-time 6 "https://127.0.0.1:8770/"
    if ($LASTEXITCODE -eq 0 -and $code -match "^2\d\d$") {
        Set-MonitorAlert $state "rocky_phone_alert_active" $false "Rocky phone companion" "Rocky phone companion HTTPS port 8770 is not responding."
        Write-MonitorLog "OK" "Rocky phone companion HTTPS :8770 healthy."
    } else {
        Set-MonitorAlert $state "rocky_phone_alert_active" $true "Rocky phone companion offline" "Rocky phone companion HTTPS port 8770 failed (curl=$LASTEXITCODE, HTTP=$code). It was left untouched."
        Write-MonitorLog "WARN" "Rocky phone companion HTTPS :8770 failed (curl=$LASTEXITCODE, HTTP=$code); left untouched."
    }
} catch {
    Set-MonitorAlert $state "rocky_phone_alert_active" $true "Rocky phone companion check failed" ("Rocky phone companion probe unavailable: " + $_.Exception.Message)
    Write-MonitorLog "WARN" "Rocky phone companion probe unavailable: $($_.Exception.Message)"
}

Save-MonitorState $state
Write-MonitorLog "INFO" "Health check finished."
