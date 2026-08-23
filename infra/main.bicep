// AssistDesk core infrastructure.
// Mirrors the CLI-provisioned environment so the whole stack is reproducible.
// Deploy: az deployment group create -g rg-assistdesk -f infra/main.bicep -p suffix=<suffix>

@description('Short unique suffix for globally-unique names, e.g. ad47343')
param suffix string

@description('Primary region for all resources except AI Search')
param location string = 'eastus2'

@description('AI Search region (eastus2 had no search capacity at build time)')
param searchLocation string = 'eastus'

param chatModel string = 'gpt-4.1-mini'
param chatModelVersion string = '2025-04-14'
param embedModel string = 'text-embedding-3-large'

// ── Foundry (AIServices) account + project ────────────────────────────────
resource foundry 'Microsoft.CognitiveServices/accounts@2026-07-01' = {
  name: 'fdy-assistdesk-${suffix}'
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: 'fdy-assistdesk-${suffix}'
    publicNetworkAccess: 'Enabled'
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2026-07-01' = {
  parent: foundry
  name: 'proj-assistdesk'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    displayName: 'proj-assistdesk'
    description: 'AssistDesk IT support agent demo'
  }
}

resource chatDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-07-01' = {
  parent: foundry
  name: chatModel
  sku: { name: 'GlobalStandard', capacity: 50 }
  properties: {
    model: { format: 'OpenAI', name: chatModel, version: chatModelVersion }
  }
}

resource embedDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-07-01' = {
  parent: foundry
  name: embedModel
  dependsOn: [chatDeployment]
  sku: { name: 'Standard', capacity: 50 }
  properties: {
    model: { format: 'OpenAI', name: embedModel, version: '1' }
  }
}

// ── Classic multi-service AI resource (Language; Content Safety lives on the
//    AIServices-kind account above) ────────────────────────────────────────
resource aiServices 'Microsoft.CognitiveServices/accounts@2026-07-01' = {
  name: 'ais-assistdesk-${suffix}'
  location: location
  kind: 'CognitiveServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: 'ais-assistdesk-${suffix}'
  }
}

// ── Azure AI Search (Basic + semantic ranker) ─────────────────────────────
resource search 'Microsoft.Search/searchServices@2025-05-01' = {
  name: 'srch-assistdesk-${suffix}'
  location: searchLocation
  sku: { name: 'basic' }
  identity: { type: 'SystemAssigned' }
  properties: {
    partitionCount: 1
    replicaCount: 1
    semanticSearch: 'standard'
  }
}

// ── Storage: knowledge blobs + ticket table ───────────────────────────────
resource storage 'Microsoft.Storage/storageAccounts@2024-01-01' = {
  name: 'stassistdesk${suffix}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2024-01-01' = {
  parent: storage
  name: 'default'
}

resource knowledgeContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2024-01-01' = {
  parent: blobService
  name: 'knowledge'
}

resource tableService 'Microsoft.Storage/storageAccounts/tableServices@2024-01-01' = {
  parent: storage
  name: 'default'
}

resource ticketsTable 'Microsoft.Storage/storageAccounts/tableServices/tables@2024-01-01' = {
  parent: tableService
  name: 'tickets'
}

// ── Key Vault + App Insights ──────────────────────────────────────────────
resource keyVault 'Microsoft.KeyVault/vaults@2024-11-01' = {
  name: 'kv-assistdesk-${suffix}'
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-assistdesk-${suffix}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
  }
}

// ── RBAC: search identity → storage (indexer) and → embeddings ────────────
var storageBlobDataReader = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions', '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1')
var cognitiveServicesOpenAIUser = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions', '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd')

resource searchReadsBlobs 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, search.id, storageBlobDataReader)
  scope: storage
  properties: {
    principalId: search.identity.principalId
    roleDefinitionId: storageBlobDataReader
    principalType: 'ServicePrincipal'
  }
}

resource searchCallsEmbeddings 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundry.id, search.id, cognitiveServicesOpenAIUser)
  scope: foundry
  properties: {
    principalId: search.identity.principalId
    roleDefinitionId: cognitiveServicesOpenAIUser
    principalType: 'ServicePrincipal'
  }
}

output projectEndpoint string = 'https://${foundry.name}.services.ai.azure.com/api/projects/${project.name}'
output searchEndpoint string = 'https://${search.name}.search.windows.net'
output storageAccountName string = storage.name
