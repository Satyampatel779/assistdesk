# Restore AssistDesk after pause-costs.ps1.
# Recreates the AI Search service (same name -> same URL, agent unchanged),
# re-enables the semantic ranker, re-assigns the search identity's RBAC,
# rebuilds the knowledge base from the blobs, rotates the admin key into the
# Foundry project connection, and smoke-tests retrieval.
#
# Usage:  . .\env.azure.ps1 ; $env:SUB_ID = az account show --query id -o tsv ; .\scripts\resume-costs.ps1

$ErrorActionPreference = "Stop"
if (-not $env:SEARCH_NAME) { throw "Dot-source env.azure.ps1 first." }
if (-not $env:SUB_ID) { $env:SUB_ID = az account show --query id -o tsv }
$proj = Split-Path $PSScriptRoot -Parent
$py = Join-Path $proj ".venv\Scripts\python.exe"

Write-Host "1/6 Creating search service (Basic, eastus)..."
az search service create --name $env:SEARCH_NAME --resource-group $env:RG `
  --location eastus --sku basic --partition-count 1 --replica-count 1 `
  --identity-type SystemAssigned -o none
az search service update --name $env:SEARCH_NAME --resource-group $env:RG `
  --semantic-search standard -o none

Write-Host "2/6 RBAC for the new search identity..."
$sp = az search service show --name $env:SEARCH_NAME -g $env:RG --query identity.principalId -o tsv
$storageId = az storage account show --name $env:STORAGE_NAME -g $env:RG --query id -o tsv
$foundryId = az cognitiveservices account show --name $env:FOUNDRY_NAME -g $env:RG --query id -o tsv
az role assignment create --assignee $sp --role "Storage Blob Data Reader" --scope $storageId -o none
az role assignment create --assignee $sp --role "Cognitive Services OpenAI User" --scope $foundryId -o none

Write-Host "3/6 Waiting 5 minutes for RBAC propagation (skipping this causes empty indexes)..."
Start-Sleep -Seconds 300

Write-Host "4/6 Rebuilding knowledge source + knowledge base (retries once if ingestion hits RBAC lag)..."
& $py (Join-Path $proj "scripts\create_knowledge_base.py")
if ($LASTEXITCODE -ne 0) {
  Write-Host "   First attempt failed; waiting 3 more minutes for RBAC and retrying..."
  Start-Sleep -Seconds 180
  & $py (Join-Path $proj "scripts\create_knowledge_base.py")
  if ($LASTEXITCODE -ne 0) { throw "Knowledge base creation failed twice - investigate before proceeding." }
}

Write-Host "5/6 Rotating admin key into env file + Foundry connection..."
$newKey = az search admin-key show --service-name $env:SEARCH_NAME --resource-group $env:RG --query primaryKey -o tsv
$envFile = Join-Path $proj "env.azure.ps1"
(Get-Content $envFile) -replace '^\$env:SEARCH_ADMIN_KEY = .*', ('$env:SEARCH_ADMIN_KEY = "' + $newKey + '"') | Set-Content $envFile
$env:SEARCH_ADMIN_KEY = $newKey
& $py (Join-Path $proj "scripts\create_connections.py")

Write-Host "6/6 Smoke-testing retrieval..."
& $py (Join-Path $proj "scripts\test_retrieval.py")

Write-Host ""
Write-Host "Restored. Ask the agent a KB question (agent/chat.py --test) to confirm end to end."
