#!/usr/bin/env bash
set -x
curl -sSL -o /tmp/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
chmod +x /tmp/cloudflared
/tmp/cloudflared --version
timeout 50 /tmp/cloudflared tunnel --no-autoupdate --url http://localhost:3000 2>&1 | head -80
