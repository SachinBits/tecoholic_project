#!/usr/bin/env bash
# Deletes everything deploy.sh created (never the resource group). Run infra/backup.sh first!
set -euo pipefail
cd "$(dirname "$0")/.."
get() { grep "^$1=" .env.azure | head -1 | cut -d= -f2-; }
RG=$(get RESOURCE_GROUP); S=$(get SUFFIX); LOC=$(get LOCATION); MLOC=$(get MODEL_LOCATION)
read -r -p "Delete ALL SiteGuard resources (suffix '$S') in $RG, including the database? [y/N] " ok
[ "$ok" = "y" ] || exit 0
for a in siteguard-web siteguard-worker; do az containerapp delete -n $a -g "$RG" --yes -o none 2>/dev/null || true; done
az containerapp env delete -n "cae-siteguard-$S" -g "$RG" --yes -o none 2>/dev/null || true
az acr delete -n "acrsiteguard$S" -g "$RG" --yes -o none 2>/dev/null || true
az postgres flexible-server delete -n "psql-siteguard-$S" -g "$RG" --yes -o none 2>/dev/null || true
az keyvault delete -n "kv-siteguard-$S" -g "$RG" -o none 2>/dev/null || true
az keyvault purge -n "kv-siteguard-$S" -l "$LOC" -o none 2>/dev/null || true
az identity delete -n "id-siteguard-$S" -g "$RG" -o none 2>/dev/null || true
az monitor app-insights component delete --app "appi-siteguard-$S" -g "$RG" -o none 2>/dev/null || true
az monitor log-analytics workspace delete -n "log-siteguard-$S" -g "$RG" --yes --force -o none 2>/dev/null || true
az storage account delete -n "stsiteguard$S" -g "$RG" --yes -o none 2>/dev/null || true
az cognitiveservices account delete -n "siteguard-ai-$S" -g "$RG" -o none 2>/dev/null || true
az cognitiveservices account purge -n "siteguard-ai-$S" -g "$RG" -l "$MLOC" -o none 2>/dev/null || true
mv .env.azure ".env.azure.deleted-$(date +%s)"
echo "Done."
