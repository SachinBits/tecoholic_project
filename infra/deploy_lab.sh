#!/usr/bin/env bash
# LabOnDemand mode: the lab policy allows ONLY one Foundry resource named
# project<LabInstance>-resource, one project project<LabInstance>, and a gpt-5.2 deployment.
# This creates exactly those, gives you the Azure AI User role, and creates the SiteGuard agents.
# The app, PostgreSQL and file storage run on your Mac (./dev.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
ENV_FILE=.env.azure
setenv() { touch "$ENV_FILE"; chmod 600 "$ENV_FILE"; python3 - "$ENV_FILE" "$1" "$2" <<'PY'
import re, sys
p, k, v = sys.argv[1:]; s = open(p).read(); line = f"{k}={v}"
s = re.sub(rf"^{k}=.*$", lambda m: line, s, flags=re.M) if re.search(rf"^{k}=", s, flags=re.M) else s.rstrip("\n") + ("\n" if s else "") + line + "\n"
open(p, "w").write(s)
PY
}
getenv() { [ -f "$ENV_FILE" ] && grep "^$1=" "$ENV_FILE" | head -1 | cut -d= -f2- || true; }

az account show >/dev/null 2>&1 || { echo "Run: az login --use-device-code"; exit 1; }
SUB=$(az account show --query id -o tsv)
if [ -n "$(getenv SUBSCRIPTION_ID)" ] && [ "$(getenv SUBSCRIPTION_ID)" != "$SUB" ]; then
  mv "$ENV_FILE" "$ENV_FILE.old-$(date +%s)"; echo "New lab detected: old .env.azure moved aside."
fi
RG=ResourceGroup1
INST=$(az group show -n $RG --query tags.LabInstance -o tsv)
LOC=$(az group show -n $RG --query location -o tsv)
AI="project${INST}-resource"; PROJ="project${INST}"; MODEL=gpt-5.2
setenv SUBSCRIPTION_ID "$SUB"; setenv RESOURCE_GROUP "$RG"; setenv MODEL_DEPLOYMENT "$MODEL"
echo "Lab $INST · $LOC · Foundry $AI / $PROJ"

echo "==> Foundry resource"
az cognitiveservices account show -n "$AI" -g $RG >/dev/null 2>&1 || \
  az cognitiveservices account create -n "$AI" -g $RG -l "$LOC" --kind AIServices --sku S0 \
    --custom-domain "$AI" --allow-project-management --assign-identity --yes -o none
AI_ID=$(az cognitiveservices account show -n "$AI" -g $RG --query id -o tsv)
echo "==> Foundry project"
az cognitiveservices account project show -n "$AI" -g $RG --project-name "$PROJ" >/dev/null 2>&1 || \
  az cognitiveservices account project create -n "$AI" -g $RG --project-name "$PROJ" -l "$LOC" -o none
setenv FOUNDRY_PROJECT_ENDPOINT "https://$AI.services.ai.azure.com/api/projects/$PROJ"
echo "==> Model deployment $MODEL"
az cognitiveservices account deployment show -n "$AI" -g $RG --deployment-name $MODEL >/dev/null 2>&1 || {
  V=$(az cognitiveservices account list-models -n "$AI" -g $RG --query "[?name=='$MODEL' && format=='OpenAI'].version" -o tsv | sort | tail -1)
  # REST instead of `az ... deployment create`: the lab policy cannot evaluate the CLI's request
  az rest --method put --url "https://management.azure.com$AI_ID/deployments/$MODEL?api-version=2025-06-01" \
    --body "{\"sku\":{\"name\":\"GlobalStandard\",\"capacity\":${MODEL_CAPACITY:-100}},\"properties\":{\"model\":{\"format\":\"OpenAI\",\"name\":\"$MODEL\",\"version\":\"$V\"}}}" -o none; }
echo "==> Azure AI User role for you"
OID=$(az ad signed-in-user show --query id -o tsv 2>/dev/null || az account get-access-token --query accessToken -o tsv | python3 -c 'import sys,json,base64;p=sys.stdin.read().split(".")[1];p+="="*(-len(p)%4);print(json.loads(base64.urlsafe_b64decode(p))["oid"])')
# Azure AI User by ID (role names cannot be looked up in lab tenants), on the resource and the project
ROLE=53ca6127-db72-4b80-b1b0-d745d6d5456d
for SCOPE in "$AI_ID" "$AI_ID/projects/$PROJ"; do
  if [ -z "$(az role assignment list --assignee "$OID" --scope "$SCOPE" --role $ROLE --query '[0].id' -o tsv 2>/dev/null)" ]; then
    az role assignment create --role $ROLE --scope "$SCOPE" --assignee-object-id "$OID" --assignee-principal-type User -o none \
      && echo "  assigned on ${SCOPE##*/}"
  fi
done
echo "==> SiteGuard agents + rule library (waits for the role to apply)"
sleep 60
for i in 1 2 3 4 5 6 7 8; do (cd backend && uv run python -m app.agents.setup) && break; echo "  retry in 30 s"; sleep 30; done
echo "Done. Start SiteGuard with ./dev.sh"
