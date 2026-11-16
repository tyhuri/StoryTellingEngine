# Read-only local deployment audit for StoryTellingEngine + Rocky.
# This script does not start, stop, restart, or modify any service or tunnel.
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
$failures = 0
$warnings = 0

function Write-Check([string]$Name, [string]$State, [string]$Detail) {
    if ($State -eq "FAIL") { $script:failures++ }
    if ($State -eq "WARN") { $script:warnings++ }
    $color = switch ($State) {
        "OK" { "Green" }
        "WARN" { "Yellow" }
        "FAIL" { "Red" }
        default { "Gray" }
    }
    Write-Host ("[{0}] {1}: {2}" -f $State, $Name, $Detail) -ForegroundColor $color
}

function Test-HttpEndpoint([string]$Name, [string]$Url) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 5
        Write-Check $Name "OK" ("HTTP {0}" -f [int]$r.StatusCode)
        return $true
    } catch {
        Write-Check $Name "FAIL" $_.Exception.Message
        return $false
    }
}

function Test-HttpStatusAndHeaders([string]$Name, [string]$Url, [int]$ExpectedStatus, [string[]]$RequiredHeaders = @()) {
    try {
        $curl = Get-Command curl.exe -ErrorAction Stop
        $response = @(& $curl.Source -sS --max-time 8 -D - -o NUL -w "STATUS:%{http_code}`n" $Url)
        if ($LASTEXITCODE -ne 0) {
            Write-Check $Name "FAIL" ("curl exit={0}" -f $LASTEXITCODE)
            return $false
        }
        $statusLine = @($response | Where-Object { $_ -match '^STATUS:' } | Select-Object -Last 1)
        $status = if ($statusLine.Count -gt 0) { [int]($statusLine[0] -replace '^STATUS:', '') } else { 0 }
        $missing = @()
        foreach ($header in $RequiredHeaders) {
            if (-not ($response | Where-Object { $_ -match "^$([regex]::Escape($header))\s*:" })) {
                $missing += $header
            }
        }
        if ($status -ne $ExpectedStatus -or $missing.Count -gt 0) {
            $detail = "HTTP $status; expected $ExpectedStatus"
            if ($missing.Count -gt 0) { $detail += "; missing headers: " + ($missing -join ", ") }
            Write-Check $Name "FAIL" $detail
            return $false
        }
        Write-Check $Name "OK" ("HTTP {0}; required headers present" -f $status)
        return $true
    } catch {
        Write-Check $Name "FAIL" $_.Exception.Message
        return $false
    }
}

Write-Host "=== LOCAL APPLICATIONS (READ ONLY) ===" -ForegroundColor Cyan
$storyOk = $false
$productionOk = $false
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8787/health" -TimeoutSec 8
    if ($health.ok) {
        $speech = if ($health.speech_model_loaded) { "loaded" } else { "not loaded (lazy/on demand)" }
        Write-Check "StoryTellingEngine :8787 /health" "OK" ("model={0}; speech={1}; resource_mode={2}" -f $health.story_model, $speech, $health.resource_mode)
        $storyOk = $true
    } else {
        Write-Check "StoryTellingEngine :8787 /health" "FAIL" "Health endpoint returned ok=false"
    }
} catch {
    Write-Check "StoryTellingEngine :8787 /health" "FAIL" $_.Exception.Message
}
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8788/health" -TimeoutSec 8
    if ($health.ok) {
        $speech = if ($health.speech_model_loaded) { "loaded" } else { "not loaded (lazy/on demand)" }
        Write-Check "StoryTellingEngine :8788 /health" "OK" ("model={0}; speech={1}; resource_mode={2}" -f $health.story_model, $speech, $health.resource_mode)
        $productionOk = $true
    } else {
        Write-Check "StoryTellingEngine :8788 /health" "FAIL" "Health endpoint returned ok=false"
    }
} catch {
    Write-Check "StoryTellingEngine :8788 /health" "FAIL" $_.Exception.Message
}
Test-HttpEndpoint "Rocky dashboard :8766" "http://127.0.0.1:8766/" | Out-Null

try {
    $curl = Get-Command curl.exe -ErrorAction Stop
    $phoneCode = & $curl.Source -k -sS -o NUL -w "%{http_code}" --max-time 6 "https://127.0.0.1:8770/"
    if ($LASTEXITCODE -eq 0 -and $phoneCode -match "^2\d\d$") {
        Write-Check "Rocky phone companion :8770" "OK" ("HTTPS HTTP {0}; self-signed local certificate" -f $phoneCode)
    } else {
        Write-Check "Rocky phone companion :8770" "FAIL" ("curl exit={0}; HTTP={1}" -f $LASTEXITCODE, $phoneCode)
    }
} catch {
    Write-Check "Rocky phone companion :8770" "WARN" ("HTTPS probe unavailable: " + $_.Exception.Message)
}

Write-Host "=== PORT OWNERSHIP ===" -ForegroundColor Cyan
$expected = @(
    @{ Port = 8787; Name = "StoryTellingEngine development" },
    @{ Port = 8788; Name = "StoryTellingEngine production" },
    @{ Port = 8766; Name = "Rocky dashboard" },
    @{ Port = 8770; Name = "Rocky phone companion" }
)
foreach ($item in $expected) {
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $item.Port -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) {
        Write-Check ($item.Name + " :" + $item.Port) "FAIL" "No listening socket"
        continue
    }
    $details = $listeners | ForEach-Object {
        $proc = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
        "{0} PID {1} ({2})" -f $_.LocalAddress, $_.OwningProcess, $(if ($proc) { $proc.ProcessName } else { "unknown" })
    }
    if ($item.Port -eq 8788) {
        $loopback = @($listeners | Where-Object { $_.LocalAddress -in @("127.0.0.1", "::1") })
        $nonLoopback = @($listeners | Where-Object { $_.LocalAddress -notin @("127.0.0.1", "::1") })
        if ($loopback.Count -eq 0 -or $nonLoopback.Count -gt 0) {
            Write-Check ($item.Name + " :" + $item.Port) "FAIL" ("Expected loopback-only binding; actual: " + ($details -join "; "))
        } else {
            Write-Check ($item.Name + " :" + $item.Port) "OK" ("Loopback-only; " + ($details -join "; "))
        }
    } else {
        Write-Check ($item.Name + " :" + $item.Port) "OK" ($details -join "; ")
    }
}

Write-Host "=== PUBLIC STORYTELLINGENGINE ROUTES ===" -ForegroundColor Cyan
$publicGuestOk = Test-HttpEndpoint "Public STE guest route" "https://story.tyhuri.hu/guest"
$publicHealthOk = Test-HttpEndpoint "Public STE health route" "https://story.tyhuri.hu/public-api/health"
$publicAdminDeniedOk = Test-HttpStatusAndHeaders "Public unauthenticated admin API" "https://story.tyhuri.hu/api/admin/users" 401 @(
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
    "Cache-Control",
    "Pragma"
)

Write-Host "=== CLOUDFLARE TUNNELS ===" -ForegroundColor Cyan
$cf = @(Get-CimInstance Win32_Process -Filter "name='cloudflared.exe'" -ErrorAction SilentlyContinue)
$named = @($cf | Where-Object { $_.CommandLine -like "*tunnel run storytelling-engine*" })
$quick = @($cf | Where-Object { $_.CommandLine -like "*--url*http://127.0.0.1:8787*" })
$task = Get-ScheduledTask -TaskName "StoryTellingEngine-CloudflareTunnel" -ErrorAction SilentlyContinue
if ($named.Count -gt 0) {
    Write-Check "Named tunnel" "OK" ("storytelling-engine process running; PID(s): " + (($named | ForEach-Object { $_.ProcessId }) -join ", "))
} elseif ($task -and $task.State -eq "Running" -and $publicGuestOk -and $publicHealthOk) {
    Write-Check "Named tunnel" "OK" "Process command line not visible; scheduled task is Running and public STE routes respond"
} else {
    Write-Check "Named tunnel" "WARN" "No named tunnel process detected"
}
if ($quick.Count -gt 0) {
    Write-Check "Quick Tunnel fallback" "OK" ("temporary sharing process running; PID(s): " + (($quick | ForEach-Object { $_.ProcessId }) -join ", "))
} elseif ($task -and $task.State -eq "Running" -and $publicGuestOk -and $publicHealthOk) {
    Write-Check "Quick Tunnel fallback" "OK" "Not active; the named tunnel is serving the public STE routes"
} else {
    Write-Check "Quick Tunnel fallback" "WARN" "No temporary Quick Tunnel process detected"
}

if ($task) {
    if ($task.State -eq "Running") {
        Write-Check "Named tunnel scheduled task" "OK" "Task state is Running"
    } else {
        Write-Check "Named tunnel scheduled task" "WARN" ("Task state is " + $task.State)
    }
} else {
    Write-Check "Named tunnel scheduled task" "WARN" "Task not found"
}

Write-Host "=== DOMAIN DELEGATION ===" -ForegroundColor Cyan
try {
    $ns = @(Resolve-DnsName -Name "tyhuri.hu" -Type NS -DnsOnly -ErrorAction Stop)
    $servers = @($ns | Where-Object { $_.NameHost } | ForEach-Object { $_.NameHost })
    if ($servers.Count -gt 0) {
        Write-Check "tyhuri.hu nameservers" "OK" ($servers -join ", ")
    } else {
        Write-Check "tyhuri.hu nameservers" "WARN" "No NS records returned"
    }
} catch {
    Write-Check "tyhuri.hu nameservers" "WARN" ("System DNS resolver query failed: " + $_.Exception.Message)
}

Write-Host "=== SUMMARY ===" -ForegroundColor Cyan
if ($storyOk -and $productionOk) {
    Write-Check "Local-first operation" "OK" "Development and production StoryTellingEngine health checks passed; this audit made no configuration changes"
} else {
    Write-Check "Local-first operation" "FAIL" "Development or production StoryTellingEngine health check failed; inspect its local logs"
}
Write-Host ("Failures: {0}; warnings: {1}" -f $failures, $warnings) -ForegroundColor Cyan
Write-Host "Audit complete. No services, ports, DNS records, or tunnel processes were changed." -ForegroundColor Cyan
if ($failures -gt 0) { exit 1 }
if ($warnings -gt 0) { exit 2 }
exit 0
