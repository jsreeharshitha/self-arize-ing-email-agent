# Master Deployment Script: Self-Arizeing Manager Stack
# --------------------------------------------------
$PROJECT_ID = gcloud config get-value project
$REGION = if ($env:CHOSEN_REGION) { $env:CHOSEN_REGION } else { "us-central1" }
$IMAGE = "$REGION-docker.pkg.dev/$PROJECT_ID/agent-repo/self-arizeing-manager-agent:latest"

# 0. Load Secrets from .env (CASCADING: submodule -> super-repo root)
$envPaths = @("../.env", "../../../.env")
foreach ($path in $envPaths) {
    if (Test-Path $path) {
        Write-Host "[*] Loading environment variables from $path..."
        Get-Content $path | ForEach-Object {
            if ($_ -match "^(?<name>[^=]+)=(?<value>['""]?)(?<val>.*)\k<value>$") {
                $varName = $Matches['name']
                $varVal = $Matches['val']
                # Only set if not already set by a more local .env
                if (-not (Get-Item -Path "env:$varName" -ErrorAction SilentlyContinue)) {
                    Set-Item -Path "env:$varName" -Value $varVal
                }
            }
        }
    }
}

# 1. Provision Vertex AI Infrastructure
$TOKEN = gcloud auth print-access-token

Write-Host "`n[1/4] Provisioning Vertex AI Data Store..."
curl.exe -X POST `
      -H "Authorization: Bearer $TOKEN" `
      -H "X-Goog-User-Project: $PROJECT_ID" `
      -H "Content-Type: application/json" `
      -d "@datastore_payload.json" `
      "https://discoveryengine.googleapis.com/v1beta/projects/$PROJECT_ID/locations/global/collections/default_collection/dataStores?dataStoreId=self-arizeing-manager-ds"

Write-Host "`n[2/4] Provisioning Vertex AI Search Engine..."
curl.exe -X POST `
      -H "Authorization: Bearer $TOKEN" `
      -H "X-Goog-User-Project: $PROJECT_ID" `
      -H "Content-Type: application/json" `
      -d "@engine_payload.json" `
      "https://discoveryengine.googleapis.com/v1beta/projects/$PROJECT_ID/locations/global/collections/default_collection/engines?engineId=self-arizeing-manager"

# 2. Build and Deploy SAM Agent
Write-Host "`n[3/4] Building and Pushing SAM Agent Image..."
gcloud builds submit --tag $IMAGE ..

Write-Host "`n[4/4] Deploying SAM Agent to Cloud Run..."
gcloud run deploy self-arizeing-manager-agent `
    --image $IMAGE `
    --platform managed --region $REGION --allow-unauthenticated `
    --memory 2Gi --cpu 1 `
    --update-env-vars="PHOENIX_COLLECTOR_ENDPOINT=https://app.phoenix.arize.com,PHOENIX_PROJECT_NAME=gmail-suite-sam,MONGO_URI=$($env:MONGO_URI),PHOENIX_API_KEY=$($env:PHOENIX_API_KEY),VOYAGE_API_KEY=$($env:VOYAGE_API_KEY),PROJECT_ID=$PROJECT_ID"

Write-Host "`n[+] Self-Arizeing Manager Stack Deployment Complete!"

# Robust Discovery of Service URL
$service_info = gcloud run services describe self-arizeing-manager-agent --platform managed --region $REGION
$service_info_str = $service_info -join "`n"
if ($service_info_str -match "URL:\s+(https?://\S+)") {
    $SERVICE_URL = $Matches[1]
}
Write-Host "`n[*] SAM Agent MCP SSE URL: $($SERVICE_URL)/mcp/sse"
Write-Host "[*] Use this URL to register the SAM tool in Vertex AI Agent Builder."
