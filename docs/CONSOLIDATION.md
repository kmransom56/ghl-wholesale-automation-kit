# GHL Codebase Consolidation Map

Verified **2026-08-29**. Use with CEK skill `ghl-wholesale-consolidation`.

## Verdict

| Repo | GHL works? | Tests | Recommendation |
|------|------------|-------|----------------|
| **ghl-wholesale-automation-kit** | ✅ Yes | 21/21 pass | **Primary deploy target** (webhooks + scoring) |
| **real_estate_ecosystem** (`ghl_repository.py`) | ✅ Yes | Manual `--health` | **Primary sync client** (buyer alignment) |
| **rei-automation-hub** | ❌ Import paths broken | None | Archive GHL scripts; do not develop here |
| **ecosystem** `ghl_automation.py` | ❌ Wrong API host | Smoke fails 404 | Deprecate |
| **ecosystem** `webhook_server.py` | ⚠️ Wrong v2 URL + missing deps | None | Fix or replace with kit `app.py` |

## Deploy the kit

```bash
cd /media/keith/NVMe/repositories/ghl-wholesale-automation-kit
./scripts/hydrate_env_from_vault.sh
source .venv/bin/activate && pytest tests/ -v
python app.py
```

GitHub: `kmransom56/ghl-wholesale-automation-kit`  
Gitea: `soverigndataadmin/ghl-wholesale-automation-kit`

## Vault

Credentials: `/media/keith/NVMe/real_estate_ecosystem/.env`  
Brain secrets: `ghl_api_key`, `ghl_location_id`, `dealdriven_password`
