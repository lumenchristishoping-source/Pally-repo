#!/usr/bin/env bash
# Starts the box: the MCP server on 8000, then a public address.
# Order of preference: Tailscale Funnel (permanent, free), then ngrok (permanent with a static domain).
set -u

mkdir -p /tmp/pally
ROOT=/workspaces/Pally-repo

# 1. the shell server
if ! pgrep -f 'box/server.mjs' > /dev/null; then
  nohup node "$ROOT/box/server.mjs" > /tmp/pally/server.log 2>&1 &
fi

# 2a. Tailscale Funnel, userspace mode (this container has no TUN and no net-admin)
if [ -n "${TAILSCALE_AUTHKEY:-}" ]; then
  sudo mkdir -p /var/lib/tailscale /var/run/tailscale
  if ! pgrep tailscaled > /dev/null; then
    sudo nohup tailscaled --tun=userspace-networking \
      --state=/var/lib/tailscale/tailscaled.state \
      --socket=/var/run/tailscale/tailscaled.sock > /tmp/pally/tailscaled.log 2>&1 &
    sleep 6
  fi
  if ! sudo tailscale status > /dev/null 2>&1; then
    sudo tailscale up --authkey="${TAILSCALE_AUTHKEY}" --hostname=pally-box --accept-dns=false > /tmp/pally/tailscale-up.log 2>&1
  fi
  sudo tailscale funnel --bg 8000 > /tmp/pally/funnel.log 2>&1
fi

# 2b. ngrok with a static domain
if [ -z "${TAILSCALE_AUTHKEY:-}" ] && [ -n "${NGROK_AUTHTOKEN:-}" ] && [ -n "${NGROK_DOMAIN:-}" ]; then
  if ! pgrep -f 'ngrok http' > /dev/null; then
    nohup npx -y ngrok http "--authtoken=${NGROK_AUTHTOKEN}" "--domain=${NGROK_DOMAIN}" 8000 --log /tmp/pally/ngrok.log > /tmp/pally/ngrok.out 2>&1 &
  fi
fi
