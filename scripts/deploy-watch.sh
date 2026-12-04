#!/usr/bin/env bash
# Set up the cloud timer that notices when the bot on the home machine has stopped.
#   scripts/deploy-watch.sh       (run in WSL, from anywhere; needs `az login`)
# Run it again to deploy new code: creating what exists already changes nothing.
#
# Reads from .env:
#   ABOGI_WATCH_GROUP       an existing resource group to put it in (required)
#   ABOGI_WATCH_APP         the function app's name, unique in Azure (default: abogi-watch-<random>)
#   ABOGI_DISCORD_TOKEN_VAULT (or ABOGI_GITHUB_TOKEN_VAULT / ABOGI_GOOGLE_TOKEN_VAULT)
#                           the Key Vault URL holding the bot token
#   ABOGI_DISCORD_TOKEN_SECRET  the secret's name (default discord-token)
#   ABOGI_DISCORD_OWNER_ID, ABOGI_TIMEZONE
# Writes ABOGI_HEARTBEAT_URL into .env (it holds the function key; it is not printed).
# Cost: a Flex Consumption app with one call and one timer run every 5 minutes
# stays inside the monthly free grant; the storage account costs cents.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/bin:$HOME/.local/bin:$PATH"

setting() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }

group="$(setting ABOGI_WATCH_GROUP)"
app="$(setting ABOGI_WATCH_APP)"
vault="$(setting ABOGI_DISCORD_TOKEN_VAULT)"
vault="${vault:-$(setting ABOGI_GITHUB_TOKEN_VAULT)}"
vault="${vault:-$(setting ABOGI_GOOGLE_TOKEN_VAULT)}"
secret="$(setting ABOGI_DISCORD_TOKEN_SECRET)"
owner="$(setting ABOGI_DISCORD_OWNER_ID)"
zone="$(setting ABOGI_TIMEZONE)"

[ -n "$group" ] || { echo "Set ABOGI_WATCH_GROUP in .env to an existing resource group." >&2; exit 1; }
[ -n "$vault" ] || { echo "Set ABOGI_DISCORD_TOKEN_VAULT in .env (the vault holding the bot token)." >&2; exit 1; }
[ -n "$owner" ] || { echo "Set ABOGI_DISCORD_OWNER_ID in .env." >&2; exit 1; }
if [ -z "$app" ]; then
  app="abogi-watch-$(tr -dc a-z0-9 </dev/urandom | head -c 6)"
  echo "ABOGI_WATCH_APP=$app" >>.env
fi
storage="$(echo "${app//-/}" | tr -dc a-z0-9 | head -c 24)"
location="$(az group show -n "$group" --query location -o tsv)"

echo "Storage account $storage in $group ($location)."
az storage account create -n "$storage" -g "$group" -l "$location" --sku Standard_LRS \
  --allow-blob-public-access false --min-tls-version TLS1_2 -o none

if ! az functionapp show -n "$app" -g "$group" -o none 2>/dev/null; then
  echo "Function app $app (Flex Consumption, Python 3.12)."
  az functionapp create -n "$app" -g "$group" --storage-account "$storage" \
    --flexconsumption-location "$location" --runtime python --runtime-version 3.12 -o none
fi

echo "Giving the app's identity read access to the vault's secrets."
principal="$(az functionapp identity assign -n "$app" -g "$group" --query principalId -o tsv)"
vault_name="$(echo "$vault" | sed -E 's#https://([^.]+)\..*#\1#')"
vault_id="$(az keyvault show -n "$vault_name" --query id -o tsv)"
az role assignment create --assignee-object-id "$principal" --assignee-principal-type ServicePrincipal \
  --role "Key Vault Secrets User" --scope "$vault_id" -o none 2>/dev/null || true

az functionapp config appsettings set -n "$app" -g "$group" -o none --settings \
  "OWNER_ID=$owner" "TIMEZONE=${zone:-UTC}" "VAULT_URL=$vault" "TOKEN_SECRET=${secret:-discord-token}"

echo "Deploying the code."
build="$(mktemp -d)"
trap 'rm -rf "$build"' EXIT
cp cloud/watch/function_app.py cloud/watch/host.json cloud/watch/requirements.txt "$build/"
cp src/abogi/watch.py "$build/watch.py"
(cd "$build" && python3 -m zipfile -c package.zip function_app.py host.json requirements.txt watch.py)
az functionapp deployment source config-zip -n "$app" -g "$group" --src "$build/package.zip" \
  --build-remote true -o none

key="$(az functionapp function keys list -n "$app" -g "$group" --function-name heartbeat --query default -o tsv)"
url="https://$(az functionapp show -n "$app" -g "$group" --query defaultHostName -o tsv)/api/heartbeat?code=$key"
if grep -q '^ABOGI_HEARTBEAT_URL=' .env; then
  sed -i "s#^ABOGI_HEARTBEAT_URL=.*#ABOGI_HEARTBEAT_URL=$url#" .env
else
  echo "ABOGI_HEARTBEAT_URL=$url" >>.env
fi
echo "Done: ABOGI_HEARTBEAT_URL is in .env. Restart the bot so it starts sending heartbeats."
