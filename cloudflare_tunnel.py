"""Control and inspect the persistent Cloudflare named tunnel Windows task."""
import json
import re
import subprocess
from pathlib import Path

TASK_NAME = "StoryTellingEngine-CloudflareTunnel"

def _powershell(script, timeout=25):
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "PowerShell command failed").strip()[-1000:])
    output = result.stdout.strip()
    return json.loads(output) if output else {}

def _status_script():
    return r"""
$ErrorActionPreference='Stop'
$t=Get-ScheduledTask -TaskName 'StoryTellingEngine-CloudflareTunnel' -ErrorAction SilentlyContinue
if(-not $t){ @{configured=$false;running=$false;state='MISSING';last_result=$null;process_ids=@()} | ConvertTo-Json -Compress; exit 0 }
$i=Get-ScheduledTaskInfo -TaskName $t.TaskName
$p=@(Get-CimInstance Win32_Process -Filter "name='cloudflared.exe'" | Where-Object { $_.CommandLine -like '*tunnel run storytelling-engine*' } | ForEach-Object { [int]$_.ProcessId })
@{configured=$true;running=($t.State -eq 'Running' -and $p.Count -gt 0);state=[string]$t.State;last_result=[int]$i.LastTaskResult;last_run=([string]$i.LastRunTime);process_ids=$p} | ConvertTo-Json -Compress
"""

def status():
    result = _powershell(_status_script())
    config = Path.home() / ".cloudflared" / "config.yml"
    try:
        match = re.search(r"^\s*-\s*hostname:\s*([^\s#]+)", config.read_text(encoding="utf-8"), re.MULTILINE)
        result["hostname"] = match.group(1) if match else ""
    except OSError:
        result["hostname"] = ""
    return result

def restart():
    script = r"""
$ErrorActionPreference='Stop'
$t=Get-ScheduledTask -TaskName 'StoryTellingEngine-CloudflareTunnel' -ErrorAction SilentlyContinue
if(-not $t){ throw "Scheduled task StoryTellingEngine-CloudflareTunnel was not found." }
if($t.State -eq 'Running'){ Stop-ScheduledTask -TaskName $t.TaskName; Start-Sleep -Seconds 2 }
# Remove stale/manual copies of this same named tunnel, but leave Quick Tunnels untouched.
Get-CimInstance Win32_Process -Filter "name='cloudflared.exe'" |
  Where-Object { $_.CommandLine -like '*tunnel run storytelling-engine*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1
Start-ScheduledTask -TaskName $t.TaskName
$until=(Get-Date).AddSeconds(18)
do {
  Start-Sleep -Milliseconds 750
  $t=Get-ScheduledTask -TaskName 'StoryTellingEngine-CloudflareTunnel'
  $p=@(Get-CimInstance Win32_Process -Filter "name='cloudflared.exe'" | Where-Object { $_.CommandLine -like '*tunnel run storytelling-engine*' } | ForEach-Object { [int]$_.ProcessId })
} while($t.State -ne 'Running' -and (Get-Date) -lt $until)
$i=Get-ScheduledTaskInfo -TaskName $t.TaskName
@{configured=$true;running=($t.State -eq 'Running' -and $p.Count -gt 0);state=[string]$t.State;last_result=[int]$i.LastTaskResult;last_run=([string]$i.LastRunTime);process_ids=$p} | ConvertTo-Json -Compress
"""
    result = _powershell(script, timeout=30)
    if not result.get("running"):
        raise RuntimeError("The scheduled task did not reach Running state. Check the Cloudflare tunnel task and its logs.")
    return result
