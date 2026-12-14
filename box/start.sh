#!/usr/bin/env bash
# Starts the box: the MCP server on 8000, then a public address.
# Installs what it needs each boot, so a container rebuild can't break it.
# The public address is retried for a couple of minutes: at boot neither
# tailscaled nor the container's network is reliably ready when this first runs.
set -u

mkdir -p /tmp/pally
ROOT=/workspaces/Pally-repo

# 1. the shell server
if ! pgrep -f 'box/server.mjs' > /dev/null; then
  nohup node "$ROOT/box/server.mjs" > /tmp/pally/server.log 2>&1 &
fi

wait_local_server() {
  for _ in $(seq 1 30); do
    curl -fsS -m 2 http://127.0.0.1:8000/health > /dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}

# 2a. Tailscale Funnel (permanent, free). Userspace mode: this container has no usable TUN.
if [ -n "${TAILSCALE_AUTHKEY:-}" ]; then
  if ! command -v tailscale > /dev/null 2>&1; then
    curl -fsSL https://tailscale.com/install.sh | sudo sh > /tmp/pally/ts-install.log 2>&1
  fi
  if command -v tailscale > /dev/null 2>&1; then
    sudo mkdir -p /var/lib/tailscale /var/run/tailscale
    if ! pgrep tailscaled > /dev/null; then
      sudo nohup tailscaled --tun=userspace-networking \
        --state=/var/lib/tailscale/tailscaled.state \
        --socket=/var/run/tailscale/tailscaled.sock > /tmp/pally/tailscaled.log 2>&1 &
      sleep 6
    fi
    wait_local_server || echo "$(date -Is) server slow to answer on 8000" >> /tmp/pally/funnel.log
    for attempt in $(seq 1 15); do
      if ! sudo tailscale status > /dev/null 2>&1; then
        sudo tailscale up --authkey="${TAILSCALE_AUTHKEY}" --hostname=pally-box --accept-dns=false >> /tmp/pally/tailscale-up.log 2>&1
      fi
      sudo tailscale funnel --bg 8000 >> /tmp/pally/funnel.log 2>&1
      if sudo tailscale funnel status 2>/dev/null | grep -q 'https://'; then
        echo "$(date -Is) funnel up on attempt ${attempt}" >> /tmp/pally/funnel.log
        break
      fi
      echo "$(date -Is) funnel not up yet, attempt ${attempt}" >> /tmp/pally/funnel.log
      sleep 8
    done
  fi
fi

# 2b. ngrok with a static domain, when Tailscale isn't configured
if [ -z "${TAILSCALE_AUTHKEY:-}" ] && [ -n "${NGROK_AUTHTOKEN:-}" ] && [ -n "${NGROK_DOMAIN:-}" ]; then
  if ! pgrep -f 'ngrok http' > /dev/null; then
    nohup npx -y ngrok http "--authtoken=${NGROK_AUTHTOKEN}" "--domain=${NGROK_DOMAIN}" 8000 --log /tmp/pally/ngrok.log > /tmp/pally/ngrok.out 2>&1 &
  fi
fi
