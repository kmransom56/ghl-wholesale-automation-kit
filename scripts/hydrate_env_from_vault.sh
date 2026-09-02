#!/usr/bin/env bash
# Hydrate project .env from the central Hermes secrets vault.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_ENV="${TARGET_ENV:-$REPO_ROOT/.env}"
EXAMPLE_ENV="$REPO_ROOT/.env.example"
VAULT_SOURCES=(
  "${VAULT_ENV:-}"
  "/media/keith/NVMe/real_estate_ecosystem/.env"
  "/media/keith/NVMe/hermes-config/assets/.env"
  "/home/keith/hermes-config/assets/.env"
)

if [[ ! -f "$EXAMPLE_ENV" ]]; then
  echo "Missing $EXAMPLE_ENV" >&2
  exit 1
fi

vault_get() {
  local key="$1"
  local source value
  for source in "${VAULT_SOURCES[@]}"; do
    [[ -z "$source" || ! -f "$source" ]] && continue
    value="$(grep -E "^${key}=" "$source" 2>/dev/null | tail -1 | cut -d= -f2- || true)"
    if [[ -n "$value" && "$value" != your_* ]]; then
      printf '%s' "$value"
      return 0
    fi
  done
  return 1
}

cp "$EXAMPLE_ENV" "$TARGET_ENV"

set_env() {
  local key="$1"
  local value="${2:-}"
  if [[ -n "$value" ]]; then
    if grep -q "^${key}=" "$TARGET_ENV"; then
      sed -i "s|^${key}=.*|${key}=${value}|" "$TARGET_ENV"
    else
      printf '\n%s=%s\n' "$key" "$value" >>"$TARGET_ENV"
    fi
  fi
}

set_env GHL_API_KEY "$(vault_get GHL_API_KEY || true)"
set_env GHL_LOCATION_ID "$(vault_get GHL_LOCATION_ID || true)"
set_env GHL_BASE_URL "$(vault_get GHL_BASE_URL || true)"
if [[ -z "$(grep '^GHL_BASE_URL=' "$TARGET_ENV" | cut -d= -f2-)" ]]; then
  set_env GHL_BASE_URL "https://services.leadconnectorhq.com"
fi
set_env GHL_PIPELINE_ID "$(vault_get GHL_PIPELINE_ID || true)"

dealdriven_user="$(vault_get DEALDRIVEN_USERNAME || true)"
[[ -z "$dealdriven_user" ]] && dealdriven_user="$(vault_get DEAL_DRIVEN_USERNAME || true)"
[[ -z "$dealdriven_user" ]] && dealdriven_user="$(vault_get DEALDRIVEN_EMAIL || true)"
[[ -z "$dealdriven_user" ]] && dealdriven_user="kmransom52@gmail.com"

dealdriven_pass="$(vault_get DEALDRIVEN_PASSWORD || true)"
[[ -z "$dealdriven_pass" ]] && dealdriven_pass="$(vault_get DEAL_DRIVEN_PASSWORD || true)"

set_env DEALDRIVEN_USERNAME "$dealdriven_user"
if [[ -n "$dealdriven_pass" ]]; then
  set_env DEALDRIVEN_PASSWORD "$dealdriven_pass"
  set_env DEAL_DRIVEN_PASSWORD "$dealdriven_pass"
else
  sed -i 's|^DEALDRIVEN_PASSWORD=.*|DEALDRIVEN_PASSWORD=|' "$TARGET_ENV"
  sed -i 's|^DEAL_DRIVEN_PASSWORD=.*|DEAL_DRIVEN_PASSWORD=|' "$TARGET_ENV" 2>/dev/null || true
fi
set_env DEAL_DRIVEN_USERNAME "$dealdriven_user"

chmod 600 "$TARGET_ENV"
echo "Hydrated $TARGET_ENV from vault sources"

missing=()
[[ -z "$(vault_get GHL_API_KEY || true)" ]] && missing+=("GHL_API_KEY")
[[ -z "$(vault_get GHL_LOCATION_ID || true)" ]] && missing+=("GHL_LOCATION_ID")
[[ -z "$dealdriven_pass" ]] && missing+=("DEALDRIVEN_PASSWORD")

if ((${#missing[@]})); then
  echo "Missing in vault: ${missing[*]}"
  echo "Add to a vault file or brain secret custody:"
  echo "  printf '%s' 'VALUE' | o2b brain secret set <name> --env-var <VAR> --allow 'python.*'"
fi
