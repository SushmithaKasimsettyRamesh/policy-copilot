#!/usr/bin/env bash
# Production deploy on Azure. Run step by step the first time.
# Prereqs: az login; az extension add --name containerapp --upgrade
set -euo pipefail
RG=rg-policy-copilot; LOC=eastus; SUFFIX=${SUFFIX:-$RANDOM}
STORAGE=stcopilot$SUFFIX; SEARCH=srch-copilot-$SUFFIX; OPENAI=aoai-copilot-$SUFFIX
REDIS=redis-copilot-$SUFFIX; PG=pg-copilot-$SUFFIX; ACR=acrcopilot$SUFFIX
APP=policy-copilot

az group create -n $RG -l $LOC

# 1. Blob Storage: the raw policy documents
az storage account create -n $STORAGE -g $RG -l $LOC --sku Standard_LRS
az storage container create --account-name $STORAGE -n policy-docs
az storage blob upload-batch --account-name $STORAGE -d policy-docs -s data/corpus

# 2. Azure AI Search (Basic tier: vectors + semantic ranker)
az search service create -n $SEARCH -g $RG -l $LOC --sku basic

# 3. Azure OpenAI: embeddings + chat deployments
az cognitiveservices account create -n $OPENAI -g $RG -l $LOC --kind OpenAI --sku S0
az cognitiveservices account deployment create -n $OPENAI -g $RG \
  --deployment-name text-embedding-3-small --model-name text-embedding-3-small \
  --model-version 1 --model-format OpenAI --sku-name Standard --sku-capacity 50
az cognitiveservices account deployment create -n $OPENAI -g $RG \
  --deployment-name gpt-4o-mini --model-name gpt-4o-mini \
  --model-version 2024-07-18 --model-format OpenAI --sku-name Standard --sku-capacity 50

# 4. Redis (answer cache) + Postgres (checkpointer, identity, conversations)
az redis create -n $REDIS -g $RG -l $LOC --sku Basic --vm-size c0
az postgres flexible-server create -n $PG -g $RG -l $LOC --tier Burstable --sku-name Standard_B1ms \
  --admin-user copilot --admin-password "Chg_$SUFFIX!" --public-access 0.0.0.0

# 5. Keys -> env
OPENAI_ENDPOINT=$(az cognitiveservices account show -n $OPENAI -g $RG --query properties.endpoint -o tsv)
OPENAI_KEY=$(az cognitiveservices account keys list -n $OPENAI -g $RG --query key1 -o tsv)
SEARCH_KEY=$(az search admin-key show --service-name $SEARCH -g $RG --query primaryKey -o tsv)
REDIS_KEY=$(az redis list-keys -n $REDIS -g $RG --query primaryKey -o tsv)
export AZURE_OPENAI_ENDPOINT=$OPENAI_ENDPOINT AZURE_OPENAI_API_KEY=$OPENAI_KEY
export AZURE_OPENAI_API_VERSION=2024-10-21 EMBED_DEPLOYMENT=text-embedding-3-small CHAT_DEPLOYMENT=gpt-4o-mini
export EMBED_BACKEND=azure LLM_BACKEND=azure VECTOR_BACKEND=azure_search
export SEARCH_ENDPOINT=https://$SEARCH.search.windows.net SEARCH_API_KEY=$SEARCH_KEY SEARCH_INDEX=policies

# 6. Create the index, then ingest (480/50 chunks -> embeddings -> index)
python deploy/create_azure_index.py
python -m app.ingest

# 7. Container build + run (API gateway/rate limits: put Azure API Management in front)
az acr create -n $ACR -g $RG --sku Basic --admin-enabled true
az acr build -r $ACR -t $APP:v1 .
az containerapp env create -n cae-copilot -g $RG -l $LOC
ACR_PASS=$(az acr credential show -n $ACR --query passwords[0].value -o tsv)
az containerapp create -n $APP -g $RG --environment cae-copilot \
  --image $ACR.azurecr.io/$APP:v1 --registry-server $ACR.azurecr.io \
  --registry-username $ACR --registry-password $ACR_PASS \
  --target-port 8000 --ingress external --min-replicas 1 --max-replicas 3 \
  --secrets openai-key=$OPENAI_KEY search-key=$SEARCH_KEY \
    redis-url="rediss://:$REDIS_KEY@$REDIS.redis.cache.windows.net:6380" \
  --env-vars EMBED_BACKEND=azure LLM_BACKEND=azure VECTOR_BACKEND=azure_search \
    AZURE_OPENAI_ENDPOINT=$OPENAI_ENDPOINT AZURE_OPENAI_API_KEY=secretref:openai-key \
    AZURE_OPENAI_API_VERSION=2024-10-21 EMBED_DEPLOYMENT=text-embedding-3-small \
    CHAT_DEPLOYMENT=gpt-4o-mini SEARCH_ENDPOINT=https://$SEARCH.search.windows.net \
    SEARCH_API_KEY=secretref:search-key SEARCH_INDEX=policies REDIS_URL=secretref:redis-url

echo "Done. Clean up with: az group delete -n $RG --yes"
