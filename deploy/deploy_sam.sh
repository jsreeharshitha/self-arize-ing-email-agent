#!/bin/bash

# Master Deployment Script: Self-Arizeing Manager Stack
# --------------------------------------------------
PROJECT_ID=$(gcloud config get-value project)
REGION="${CHOSEN_REGION:-us-central1}"
IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/agent-repo/self-arizeing-manager-agent:latest"

# 0. Load Secrets from .env (CASCADING: submodule -> super-repo root)
ENV_PATHS=("../.env" "../../../.env")
for path in "${ENV_PATHS[@]}"; do
    if [ -f "$path" ]; then
        echo "[*] Loading environment variables from $path..."
        # Robust loading: strip quotes and handle comments
        export $(grep -v '^#' "$path" | sed 's/[\"'\'']//g' | xargs)
    fi
done

# 1. Provision Vertex AI Infrastructure
TOKEN=$(gcloud auth print-access-token)

echo -e "\n[1/4] Provisioning Vertex AI Data Store..."
curl -X POST \
      -H "Authorization: Bearer $TOKEN" \
      -H "X-Goog-User-Project: $PROJECT_ID" \
      -H "Content-Type: application/json" \
      -d "@datastore_payload.json" \
      "https://discoveryengine.googleapis.com/v1beta/projects/$PROJECT_ID/locations/global/collections/default_collection/dataStores?dataStoreId=self-arizeing-manager-ds"

echo -e "\n[2/4] Provisioning Vertex AI Search Engine..."
curl -X POST \
      -H "Authorization: Bearer $TOKEN" \
      -H "X-Goog-User-Project: $PROJECT_ID" \
      -H "Content-Type: application/json" \
      -d "@engine_payload.json" \
      "https://discoveryengine.googleapis.com/v1beta/projects/$PROJECT_ID/locations/global/collections/default_collection/engines?engineId=self-arizeing-manager"

# 2. Build and Deploy SAM Agent
echo -e "\n[3/4] Building and Pushing SAM Agent Image..."
gcloud builds submit --tag $IMAGE ..

echo -e "\n[4/4] Deploying SAM Agent to Cloud Run..."
gcloud run deploy self-arizeing-manager-agent \
    --image $IMAGE \
    --platform managed --region $REGION --allow-unauthenticated \
    --set-env-vars="PHOENIX_COLLECTOR_ENDPOINT=https://app.phoenix.arize.com,PHOENIX_PROJECT_NAME=gmail-suite-sam,MONGO_URI=$MONGO_URI,PHOENIX_API_KEY=$PHOENIX_API_KEY,VOYAGE_API_KEY=$VOYAGE_API_KEY,PROJECT_ID=$PROJECT_ID"

echo -e "\n✅ Self-Arizeing Manager Stack Deployment Complete!"

# Robust Discovery of Service URL
SERVICE_INFO=$(gcloud run services describe self-arizeing-manager-agent --platform managed --region $REGION)
SERVICE_URL=$(echo "$SERVICE_INFO" | grep -oP 'URL:\s+\K(https?://\S+)')

echo -e "\n🔗 SAM Agent MCP SSE URL: ${SERVICE_URL}/mcp/sse"
echo "👉 Use this URL to register the SAM tool in Vertex AI Agent Builder."
