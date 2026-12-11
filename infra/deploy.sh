#!/usr/bin/env bash
# SiteGuard: create the whole SaaS in one Azure resource group with the Azure CLI.
# Idempotent: safe to re-run (it skips what exists). About 20-25 minutes from empty.
#
#   ./infra/deploy.sh          everything (default)
#   ./infra/deploy.sh core     Foundry + model + agents, PostgreSQL, Storage, monitoring, Key Vault
#                              (enough to run the app from your laptop)
#   ./infra/deploy.sh app      build the image and (re)deploy the two Container Apps
#
# Optional env vars:
#   RESOURCE_GROUP    default ResourceGroup1 (never created or deleted by this script)
#   LOCATION          default: the resource group's region
#   MODEL_LOCATION    region of the Foundry resource + model (default LOCATION)
#   PG_LOCATION       region of PostgreSQL (default LOCATION)
#   MODEL_CANDIDATES  default "gpt-4.1 gpt-4o gpt-4.1-mini gpt-5-mini"
#   MODEL_CAPACITY    thousand tokens/minute, default 30
#   WORKER_REPLICAS   default 1
set -euo pipefail
cd "$(dirname "$0")/.."
ENV_FILE=.env.azure
STAGE="${1:-all}"

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[warn] %s\033[0m\n' "$*"; }
setenv() {
  touch "$ENV_FILE"; chmod 600 "$ENV_FILE"
  python3 - "$ENV_FILE" "$1" "$2" <<'PY'
import re, sys
p, k, v = sys.argv[1:]
s = open(p).read()
line = f"{k}={v}"
if re.search(rf"^{k}=.*$", s, flags=re.M):
    s = re.sub(rf"^{k}=.*$", lambda m: line, s, flags=re.M)
else:
    s = s.rstrip("\n") + ("\n" if s else "") + line + "\n"
open(p, "w").write(s)
PY
}
getenv() { [ -f "$ENV_FILE" ] && grep "^$1=" "$ENV_FILE" | head -1 | cut -d= -f2- || true; }
secret() { python3 -c "import secrets,string;a=string.ascii_letters+string.digits;print('Sg'+''.join(secrets.choice(a) for _ in range($1))+'-9')"; }

az config set extension.use_dynamic_install=yes_without_prompt extension.dynamic_install_allow_preview=true >/dev/null 2>&1 || true
az account show >/dev/null 2>&1 || { echo "Sign in first: az login --use-device-code (see docs/foundry_guide.md)"; exit 1; }
SUB_ID=$(az account show --query id -o tsv)
SUB_SAVED=$(getenv SUBSCRIPTION_ID)
if [ -n "$SUB_SAVED" ] && [ "$SUB_SAVED" != "$SUB_ID" ]; then
  echo "$ENV_FILE belongs to another subscription (an old lab?)."
  echo "Run: mv $ENV_FILE $ENV_FILE.old   and start again (restore data with infra/restore.sh)."
  exit 1
fi

RG="${RESOURCE_GROUP:-$(getenv RESOURCE_GROUP)}"; RG="${RG:-ResourceGroup1}"
az group show -n "$RG" >/dev/null || { echo "Resource group $RG not found."; exit 1; }
LOCATION="${LOCATION:-$(getenv LOCATION)}"; LOCATION="${LOCATION:-$(az group show -n "$RG" --query location -o tsv)}"
MODEL_LOCATION="${MODEL_LOCATION:-$(getenv MODEL_LOCATION)}"; MODEL_LOCATION="${MODEL_LOCATION:-$LOCATION}"
PG_LOCATION="${PG_LOCATION:-$(getenv PG_LOCATION)}"; PG_LOCATION="${PG_LOCATION:-$LOCATION}"
SUFFIX="$(getenv SUFFIX)"; SUFFIX="${SUFFIX:-$(LC_ALL=C tr -dc 'a-z0-9' </dev/urandom | head -c 5)}"

AI_NAME="siteguard-ai-$SUFFIX";  PROJECT_NAME="siteguard"
PG_NAME="psql-siteguard-$SUFFIX"; PG_DB="siteguard"; PG_USER="sgadmin"
ST_NAME="stsiteguard$SUFFIX";    KV_NAME="kv-siteguard-$SUFFIX"
LAW_NAME="log-siteguard-$SUFFIX"; APPI_NAME="appi-siteguard-$SUFFIX"
ACR_NAME="acrsiteguard$SUFFIX";  ACA_ENV="cae-siteguard-$SUFFIX"; ID_NAME="id-siteguard-$SUFFIX"

for kv in "SUBSCRIPTION_ID=$SUB_ID" "RESOURCE_GROUP=$RG" "SUFFIX=$SUFFIX" "LOCATION=$LOCATION" \
          "MODEL_LOCATION=$MODEL_LOCATION" "PG_LOCATION=$PG_LOCATION"; do setenv "${kv%%=*}" "${kv#*=}"; done
echo "Subscription $SUB_ID · group $RG · region $LOCATION (model $MODEL_LOCATION, db $PG_LOCATION) · suffix $SUFFIX"

me_object_id() {
  az ad signed-in-user show --query id -o tsv 2>/dev/null && return
  az account get-access-token --query accessToken -o tsv | python3 -c '
import sys, json, base64
p = sys.stdin.read().split(".")[1]; p += "=" * (-len(p) % 4)
print(json.loads(base64.urlsafe_b64decode(p))["oid"])'
}
assign() {  # ROLE SCOPE PRINCIPAL [TYPE]
  az role assignment create --role "$1" --scope "$2" --assignee-object-id "$3" \
    --assignee-principal-type "${4:-User}" -o none 2>/dev/null && echo "  role '$1' ok" \
    || warn "Could not assign '$1'. You need Owner (or User Access Administrator) on $RG."
}

start_postgres() {
  if az postgres flexible-server show -n "$PG_NAME" -g "$RG" >/dev/null 2>&1; then return; fi
  PG_PASS="$(getenv PG_PASSWORD)"; [ -z "$PG_PASS" ] && PG_PASS="$(secret 28)" && setenv PG_PASSWORD "$PG_PASS"
  log "PostgreSQL $PG_NAME: creating in the background (5-10 min)"
  ( az postgres flexible-server create -n "$PG_NAME" -g "$RG" -l "$PG_LOCATION" \
      --tier Burstable --sku-name Standard_B1ms --storage-size 32 --version 16 \
      --admin-user "$PG_USER" --admin-password "$PG_PASS" --public-access 0.0.0.0 --yes -o none \
      > /tmp/sg_pg.log 2>&1 && echo ok >> /tmp/sg_pg.log || echo FAILED >> /tmp/sg_pg.log ) &
  PG_JOB=$!
}

finish_postgres() {
  if [ -n "${PG_JOB:-}" ]; then
    log "Waiting for PostgreSQL"; wait "$PG_JOB" || true
    grep -q FAILED /tmp/sg_pg.log && { cat /tmp/sg_pg.log; echo "PostgreSQL failed. Try PG_LOCATION=<another region>."; exit 1; }
  fi
  az postgres flexible-server db show -g "$RG" -s "$PG_NAME" -n "$PG_DB" >/dev/null 2>&1 || \
    az postgres flexible-server db create -g "$RG" -s "$PG_NAME" -n "$PG_DB" -o none
  MYIP=$(curl -s https://api.ipify.org || true)
  [ -n "$MYIP" ] && az postgres flexible-server firewall-rule create -g "$RG" -n "$PG_NAME" \
      --rule-name "deployer-$(echo "$MYIP" | tr . -)" --start-ip-address "$MYIP" --end-ip-address "$MYIP" -o none \
      && echo "  firewall: allowed your IP $MYIP"
  PG_PASS="$(getenv PG_PASSWORD)"
  setenv DATABASE_URL "postgresql+psycopg://$PG_USER:$PG_PASS@$PG_NAME.postgres.database.azure.com:5432/$PG_DB?sslmode=require"
}

deploy_core() {
  log "Registering resource providers (ignored if not allowed)"
  for p in Microsoft.CognitiveServices Microsoft.Storage Microsoft.KeyVault Microsoft.Insights \
           Microsoft.OperationalInsights Microsoft.App Microsoft.ContainerRegistry \
           Microsoft.DBforPostgreSQL Microsoft.ManagedIdentity; do
    az provider register -n "$p" -o none 2>/dev/null || true
  done
  start_postgres

  log "1/6 Microsoft Foundry resource $AI_NAME + project $PROJECT_NAME"
  az cognitiveservices account show -n "$AI_NAME" -g "$RG" >/dev/null 2>&1 || \
    az cognitiveservices account create -n "$AI_NAME" -g "$RG" -l "$MODEL_LOCATION" --kind AIServices \
      --sku S0 --custom-domain "$AI_NAME" --allow-project-management --assign-identity --yes -o none
  AI_ID=$(az cognitiveservices account show -n "$AI_NAME" -g "$RG" --query id -o tsv)
  az cognitiveservices account project show -n "$AI_NAME" -g "$RG" --project-name "$PROJECT_NAME" >/dev/null 2>&1 || \
    az cognitiveservices account project create -n "$AI_NAME" -g "$RG" --project-name "$PROJECT_NAME" \
      -l "$MODEL_LOCATION" --display-name "SiteGuard" --assign-identity -o none
  PROJECT_ID="$AI_ID/projects/$PROJECT_NAME"
  setenv FOUNDRY_PROJECT_ENDPOINT "https://$AI_NAME.services.ai.azure.com/api/projects/$PROJECT_NAME"

  log "2/6 Model deployment"
  DEPLOYED=$(getenv MODEL_DEPLOYMENT)
  if [ -z "$DEPLOYED" ] || ! az cognitiveservices account deployment show -n "$AI_NAME" -g "$RG" --deployment-name "$DEPLOYED" >/dev/null 2>&1; then
    DEPLOYED=""
    for M in ${MODEL_CANDIDATES:-gpt-4.1 gpt-4o gpt-4.1-mini gpt-5-mini}; do
      V=$(az cognitiveservices account list-models -n "$AI_NAME" -g "$RG" \
            --query "[?name=='$M' && format=='OpenAI'].version" -o tsv 2>/dev/null | sort | tail -1)
      [ -z "$V" ] && { echo "  $M not offered in $MODEL_LOCATION"; continue; }
      echo "  trying $M ($V), Global Standard, ${MODEL_CAPACITY:-30}K TPM"
      if az cognitiveservices account deployment create -n "$AI_NAME" -g "$RG" --deployment-name "$M" \
           --model-name "$M" --model-version "$V" --model-format OpenAI --sku-name GlobalStandard \
           --sku-capacity "${MODEL_CAPACITY:-30}" -o none 2>/tmp/sg_dep_err; then DEPLOYED="$M"; break
      else warn "$M: $(tail -1 /tmp/sg_dep_err)"; fi
    done
    [ -z "$DEPLOYED" ] && { echo "No model could be deployed. Run ./infra/check_quota.sh, then retry with MODEL_LOCATION=swedencentral."; exit 1; }
  fi
  setenv MODEL_DEPLOYMENT "$DEPLOYED"; echo "  model: $DEPLOYED"

  log "3/6 Storage $ST_NAME (blobs: photos, evidence, policies, reports · queue: photo-jobs)"
  az storage account show -n "$ST_NAME" -g "$RG" >/dev/null 2>&1 || \
    az storage account create -n "$ST_NAME" -g "$RG" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 \
      --min-tls-version TLS1_2 --allow-blob-public-access false -o none
  ST_ID=$(az storage account show -n "$ST_NAME" -g "$RG" --query id -o tsv)
  for c in photos evidence policies reports; do
    az storage container-rm create --storage-account "$ST_NAME" -g "$RG" -n "$c" -o none 2>/dev/null || true
  done
  setenv STORAGE_BLOB_URL "https://$ST_NAME.blob.core.windows.net"
  setenv STORAGE_QUEUE_URL "https://$ST_NAME.queue.core.windows.net"

  log "4/6 Log Analytics + Application Insights (Foundry tracing)"
  az monitor log-analytics workspace show -n "$LAW_NAME" -g "$RG" >/dev/null 2>&1 || \
    az monitor log-analytics workspace create -n "$LAW_NAME" -g "$RG" -l "$LOCATION" -o none
  LAW_ID=$(az monitor log-analytics workspace show -n "$LAW_NAME" -g "$RG" --query id -o tsv)
  az monitor app-insights component show --app "$APPI_NAME" -g "$RG" >/dev/null 2>&1 || \
    az monitor app-insights component create --app "$APPI_NAME" -g "$RG" -l "$LOCATION" --workspace "$LAW_ID" --kind web -o none
  APPI_ID=$(az monitor app-insights component show --app "$APPI_NAME" -g "$RG" --query id -o tsv)
  APPI_CONN=$(az monitor app-insights component show --app "$APPI_NAME" -g "$RG" --query connectionString -o tsv)
  setenv APPLICATIONINSIGHTS_CONNECTION_STRING "$APPI_CONN"
  printf '{"properties":{"category":"AppInsights","target":"%s","authType":"ApiKey","isSharedToAll":false,"credentials":{"key":"%s"},"metadata":{"ApiType":"Azure","ResourceId":"%s"}}}' \
    "$APPI_ID" "$APPI_CONN" "$APPI_ID" > /tmp/sg_conn.json
  az rest --method put --url "https://management.azure.com$PROJECT_ID/connections/appinsights?api-version=2025-06-01" \
    --body @/tmp/sg_conn.json -o none 2>/dev/null && echo "  connected to the Foundry project (Tracing)" \
    || warn "Connect App Insights by hand: Foundry portal > Observability/Tracing > Connect > $APPI_NAME"
  rm -f /tmp/sg_conn.json

  finish_postgres
  JWT="$(getenv JWT_SECRET)"; [ -z "$JWT" ] && JWT="$(secret 48)" && setenv JWT_SECRET "$JWT"

  log "5/6 Key Vault $KV_NAME + managed identity $ID_NAME"
  az keyvault show -n "$KV_NAME" -g "$RG" >/dev/null 2>&1 || \
    az keyvault create -n "$KV_NAME" -g "$RG" -l "$LOCATION" --enable-rbac-authorization false -o none
  az keyvault secret set --vault-name "$KV_NAME" -n database-url --value "$(getenv DATABASE_URL)" -o none
  az keyvault secret set --vault-name "$KV_NAME" -n jwt-secret --value "$JWT" -o none
  az keyvault secret set --vault-name "$KV_NAME" -n appinsights --value "$APPI_CONN" -o none
  az identity show -n "$ID_NAME" -g "$RG" >/dev/null 2>&1 || az identity create -n "$ID_NAME" -g "$RG" -l "$LOCATION" -o none
  MI_PRINCIPAL=$(az identity show -n "$ID_NAME" -g "$RG" --query principalId -o tsv)
  az keyvault set-policy -n "$KV_NAME" --object-id "$MI_PRINCIPAL" --secret-permissions get list -o none

  log "Role assignments (you: local tools · app identity: Container Apps)"
  ME=$(me_object_id)
  for who in "$ME User" "$MI_PRINCIPAL ServicePrincipal"; do
    set -- $who
    assign "Azure AI User" "$AI_ID" "$1" "$2"
    assign "Storage Blob Data Contributor" "$ST_ID" "$1" "$2"
    assign "Storage Queue Data Contributor" "$ST_ID" "$1" "$2"
  done

  log "6/6 Database schema + Foundry agents"
  (cd backend && uv run alembic upgrade head)
  echo "  waiting 60 s for role assignments to apply ..."; sleep 60
  for i in 1 2 3; do
    (cd backend && uv run python -m app.agents.setup $( [ -n "$(getenv RULES_VECTOR_STORE_ID)" ] && echo --reuse-vector-store )) && break
    warn "agent setup failed (attempt $i), retrying in 30 s"; sleep 30
  done
}

deploy_app() {
  [ -z "$(getenv DATABASE_URL)" ] && { echo "Run './infra/deploy.sh core' first."; exit 1; }
  ID_ID=$(az identity show -n "$ID_NAME" -g "$RG" --query id -o tsv)
  ID_CLIENT=$(az identity show -n "$ID_NAME" -g "$RG" --query clientId -o tsv)
  MI_PRINCIPAL=$(az identity show -n "$ID_NAME" -g "$RG" --query principalId -o tsv)
  TAG="$(date +%Y%m%d%H%M%S)"

  log "Container Registry $ACR_NAME"
  az acr show -n "$ACR_NAME" -g "$RG" >/dev/null 2>&1 || az acr create -n "$ACR_NAME" -g "$RG" -l "$LOCATION" --sku Basic -o none
  ACR_ID=$(az acr show -n "$ACR_NAME" -g "$RG" --query id -o tsv)
  assign "AcrPull" "$ACR_ID" "$MI_PRINCIPAL" ServicePrincipal
  IMAGE="$ACR_NAME.azurecr.io/siteguard:$TAG"

  log "Build image $IMAGE"
  if ! az acr build -r "$ACR_NAME" -t "siteguard:$TAG" . -o none 2>/tmp/sg_build_err; then
    warn "Cloud build not allowed ($(tail -1 /tmp/sg_build_err)); building locally with Docker"
    az acr login -n "$ACR_NAME"
    docker buildx build --platform linux/amd64 -t "$IMAGE" --push .
  fi

  log "Container Apps environment $ACA_ENV"
  az containerapp env show -n "$ACA_ENV" -g "$RG" >/dev/null 2>&1 || \
    az containerapp env create -n "$ACA_ENV" -g "$RG" -l "$LOCATION" -o none
  KV_URI="https://$KV_NAME.vault.azure.net/secrets"
  SECRETS=("db=keyvaultref:$KV_URI/database-url,identityref:$ID_ID"
           "jwt=keyvaultref:$KV_URI/jwt-secret,identityref:$ID_ID"
           "appi=keyvaultref:$KV_URI/appinsights,identityref:$ID_ID")
  ENVS=(DATABASE_URL=secretref:db JWT_SECRET=secretref:jwt APPLICATIONINSIGHTS_CONNECTION_STRING=secretref:appi
        AZURE_CLIENT_ID="$ID_CLIENT" FOUNDRY_PROJECT_ENDPOINT="$(getenv FOUNDRY_PROJECT_ENDPOINT)"
        MODEL_DEPLOYMENT="$(getenv MODEL_DEPLOYMENT)" STORAGE_BLOB_URL="$(getenv STORAGE_BLOB_URL)"
        STORAGE_QUEUE_URL="$(getenv STORAGE_QUEUE_URL)" COOKIE_SECURE=true)

  upsert() {  # NAME extra-args...
    local name=$1; shift
    if az containerapp show -n "$name" -g "$RG" >/dev/null 2>&1; then
      az containerapp secret set -n "$name" -g "$RG" --secrets "${SECRETS[@]}" -o none
      az containerapp update -n "$name" -g "$RG" --image "$IMAGE" --set-env-vars "${ENVS[@]}" ${EXTRA_ENV[@]+"${EXTRA_ENV[@]}"} -o none
    else
      az containerapp create -n "$name" -g "$RG" --environment "$ACA_ENV" --image "$IMAGE" \
        --registry-server "$ACR_NAME.azurecr.io" --registry-identity "$ID_ID" --user-assigned "$ID_ID" \
        --secrets "${SECRETS[@]}" --env-vars "${ENVS[@]}" ${EXTRA_ENV[@]+"${EXTRA_ENV[@]}"} "$@" -o none
    fi
  }

  log "Web app siteguard-web (API + React)"
  EXTRA_ENV=()
  upsert siteguard-web --target-port 8000 --ingress external --min-replicas 1 --max-replicas 3 --cpu 1.0 --memory 2.0Gi
  WEB_URL="https://$(az containerapp show -n siteguard-web -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)"
  setenv PUBLIC_URL "$WEB_URL"
  az containerapp update -n siteguard-web -g "$RG" --set-env-vars PUBLIC_URL="$WEB_URL" -o none

  log "Worker siteguard-worker (photo queue → Foundry agent)"
  EXTRA_ENV=(PUBLIC_URL="$WEB_URL")
  upsert siteguard-worker --min-replicas "${WORKER_REPLICAS:-1}" --max-replicas "${WORKER_REPLICAS:-1}" \
    --cpu 1.0 --memory 2.0Gi --command /app/.venv/bin/python --args /app/backend/run_worker.py

  echo "  waiting for the web app ..."
  for _ in $(seq 1 30); do curl -sf "$WEB_URL/api/health" >/dev/null && break; sleep 10; done
  curl -s "$WEB_URL/api/health"; echo
  log "Done. SiteGuard is live at: $WEB_URL"
}

case "$STAGE" in
  core) deploy_core ;;
  app)  deploy_app ;;
  all)  deploy_core; deploy_app ;;
  *) echo "usage: $0 [all|core|app]"; exit 1 ;;
esac
echo; echo "Settings saved in $ENV_FILE (private; never commit it)."
