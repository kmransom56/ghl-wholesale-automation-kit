#!/usr/bin/env bash
# Register ghl-automation.netintegrate.net on the existing Cloudflare Tunnel.
set -euo pipefail

HOSTNAME="ghl-automation.netintegrate.net"
ORIGIN="http://localhost:11139"
TUNNEL_ID="04ad1ba4-8876-4576-a59c-11e45526189b"
TUNNEL_CNAME="${TUNNEL_ID}.cfargotunnel.com"
ACCOUNT_ID="0f0471e3df2ffed1d1b04c293d1687b4"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -f /media/keith/NVMe/hermes-config/assets/.env ]]; then
  # shellcheck disable=SC1091
  set -a
  source /media/keith/NVMe/hermes-config/assets/.env
  set +a
fi

TOKEN="${CLOUDFLARE_API_TOKEN:-${CLOUDFLARE_API_KEY:-}}"
if [[ -z "$TOKEN" ]]; then
  echo "Missing CLOUDFLARE_API_TOKEN" >&2
  exit 1
fi

python3 - <<PY
import json, os, urllib.request
token = os.environ["TOKEN"]
account = os.environ["ACCOUNT_ID"]
tunnel = os.environ["TUNNEL_ID"]
hostname = os.environ["HOSTNAME"]
origin = os.environ["ORIGIN"]

def api(method, path, body=None):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())

zone = api("GET", "/zones?name=netintegrate.net")["result"][0]
zone_id = zone["id"]
existing = api("GET", f"/zones/{zone_id}/dns_records?type=CNAME&name={hostname}")["result"]
payload = {"type": "CNAME", "name": hostname, "content": os.environ["TUNNEL_CNAME"], "proxied": True}
if existing:
    api("PATCH", f"/zones/{zone_id}/dns_records/{existing[0]['id']}", payload)
    print(f"DNS updated: {hostname}")
else:
    api("POST", f"/zones/{zone_id}/dns_records", payload)
    print(f"DNS created: {hostname}")

cfg = api("GET", f"/accounts/{account}/cfd_tunnel/{tunnel}/configurations")
ingress = list(cfg["result"]["config"]["ingress"])
if not any(r.get("hostname") == hostname for r in ingress):
    catch = ingress.pop()
    ingress.append({"hostname": hostname, "service": origin})
    ingress.append(catch)
    api("PUT", f"/accounts/{account}/cfd_tunnel/{tunnel}/configurations", {
        "config": {"ingress": ingress, "warp-routing": {"enabled": False}}
    })
    print(f"Tunnel ingress added: {hostname} -> {origin}")
else:
    print(f"Tunnel ingress already present: {hostname}")
PY

echo "Verify: curl -s https://${HOSTNAME}/health"
