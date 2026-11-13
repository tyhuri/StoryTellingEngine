# StoryTellingEngine health probe
$ErrorActionPreference = "Stop"
$Url = if ($env:STORY_ENGINE_HEALTH_URL) { $env:STORY_ENGINE_HEALTH_URL } else { "http://127.0.0.1:8787/health" }
$Response = Invoke-RestMethod -Uri $Url -TimeoutSec 8
if (-not $Response.ok) { throw "StoryTellingEngine health endpoint returned an unhealthy state." }
Write-Output ("OK {0} | model={1} | speech_loaded={2} | resource_mode={3}" -f $Response.service, $Response.story_model, $Response.speech_model_loaded, $Response.resource_mode)
