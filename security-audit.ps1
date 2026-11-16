# Read-only security posture audit. No settings or firewall rules are changed.
$ErrorActionPreference = "Continue"
$Root = $PSScriptRoot
Set-Location $Root
$failures = 0
$warnings = 0
function Check([string]$Name, [bool]$Ok, [string]$Detail, [bool]$WarningOnly = $false) {
    if ($Ok) {
        Write-Host "[PASS] $Name - $Detail" -ForegroundColor Green
    } elseif ($WarningOnly) {
        $script:warnings++
        Write-Host "[WARN] $Name - $Detail" -ForegroundColor Yellow
    } else {
        $script:failures++
        Write-Host "[FAIL] $Name - $Detail" -ForegroundColor Red
    }
}

Write-Host "=== SOURCE CONTROL / SECRET HYGIENE ===" -ForegroundColor Cyan
$tracked = @(git ls-files -- .env data/ .venv/ *.pem *.key)
Check "Runtime secrets and data not tracked" ($tracked.Count -eq 0) $(if ($tracked.Count) { $tracked -join ", " } else { ".env, data/, .venv/, and private key files are absent from Git" })
$ignoredEnv = git check-ignore .env 2>$null
Check ".env is ignored" ([bool]$ignoredEnv) $(if ($ignoredEnv) { ".env is ignored by $ignoredEnv" } else { ".env is not ignored" })
$ignoredData = git check-ignore data/ 2>$null
Check "data directory is ignored" ([bool]$ignoredData) $(if ($ignoredData) { "data/ is ignored by $ignoredData" } else { "data/ is not ignored" })

Write-Host "=== APPLICATION SECURITY HEADERS ===" -ForegroundColor Cyan
try {
    $r = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8787/health" -TimeoutSec 5
    Check "X-Content-Type-Options" ($r.Headers["X-Content-Type-Options"] -eq "nosniff") "nosniff"
    Check "X-Frame-Options" ($r.Headers["X-Frame-Options"] -eq "DENY") "DENY"
    Check "Referrer-Policy" ($r.Headers["Referrer-Policy"] -eq "no-referrer") "no-referrer"
} catch {
    Check "StoryTellingEngine health endpoint" $false $_.Exception.Message
}

Write-Host "=== EXTERNAL ROUTE BOUNDARY ===" -ForegroundColor Cyan
try {
    $code = & (Get-Command curl.exe -ErrorAction Stop).Source -sS -o NUL -w "%{http_code}" -H "CF-Connecting-IP: 203.0.113.9" --max-time 5 "http://127.0.0.1:8787/api/admin/users"
    Check "Cloudflare-origin request cannot access admin API" ($LASTEXITCODE -eq 0 -and $code -in @("401", "403", "404")) ("HTTP " + $code + " (deny response)")
} catch {
    Check "Cloudflare-origin request cannot access admin API" $false $_.Exception.Message
}

Write-Host "=== WINDOWS FIREWALL ===" -ForegroundColor Cyan
try {
    $profiles = @(Get-NetFirewallProfile -ErrorAction Stop)
    foreach ($profile in $profiles) {
        Check ("Firewall profile " + $profile.Name) ([bool]$profile.Enabled) ("Enabled=" + $profile.Enabled) $true
    }
} catch {
    Check "Windows Firewall profile inspection" $false $_.Exception.Message $true
}

Write-Host "=== LOCAL TRUST BOUNDARY ===" -ForegroundColor Cyan
Check "StoryTellingEngine listener" (@(Get-NetTCPConnection -State Listen -LocalPort 8787 -ErrorAction SilentlyContinue).Count -gt 0) "TCP 8787 is listening"
Check "Rocky dashboard listener" (@(Get-NetTCPConnection -State Listen -LocalPort 8766 -ErrorAction SilentlyContinue).Count -gt 0) "TCP 8766 is listening; LAN exposure is controlled by its separate firewall rule" $true
Check "Rocky phone companion listener" (@(Get-NetTCPConnection -State Listen -LocalPort 8770 -ErrorAction SilentlyContinue).Count -gt 0) "TCP 8770 is listening" $true

Write-Host "=== SUMMARY ===" -ForegroundColor Cyan
Write-Host ("Failures: {0}; warnings: {1}" -f $failures, $warnings)
if ($failures -gt 0) { exit 1 }
Write-Host "No configuration, account, firewall, or DNS changes were made." -ForegroundColor Cyan
