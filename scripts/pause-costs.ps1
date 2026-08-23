# Pause AssistDesk running costs.
# Deletes ONLY the AI Search service (the one resource that bills while idle,
# ~$0.10/hr). Documents stay in blob storage; everything else stays deployed
# and costs ~nothing idle. Restore with scripts/resume-costs.ps1.
#
# Usage:  . .\env.azure.ps1 ; .\scripts\pause-costs.ps1

$ErrorActionPreference = "Stop"
if (-not $env:SEARCH_NAME) { throw "Dot-source env.azure.ps1 first." }

Write-Host "Deleting search service $($env:SEARCH_NAME) (removes knowledge base + index; docs stay in blob)..."
az search service delete --name $env:SEARCH_NAME --resource-group $env:RG --yes

Write-Host ""
Write-Host "Paused. Remaining idle cost is well under `$1/month."
Write-Host "The agent's knowledge tool will fail until you run scripts/resume-costs.ps1."
Write-Host "Run the resume script 1-2 days BEFORE the interview, not the morning of."
