#!/usr/bin/env bash
# Shows Global Standard quota for vision-capable models in a region.
#   ./infra/check_quota.sh [region]      default: the resource group's region
set -euo pipefail
RG="${RESOURCE_GROUP:-ResourceGroup1}"
LOC="${1:-$(az group show -n "$RG" --query location -o tsv)}"
echo "Region: $LOC"
az cognitiveservices usage list -l "$LOC" \
  --query "[?contains(name.value,'GlobalStandard') && (contains(name.value,'gpt-4.1') || contains(name.value,'gpt-4o') || contains(name.value,'gpt-5'))].{model:name.value, used:currentValue, limit:limit}" \
  -o table
echo
echo "limit = thousands of tokens per minute you can deploy. SiteGuard needs about 10-30."
echo "If everything shows 0, try: ./infra/check_quota.sh swedencentral  (or eastus2)"
