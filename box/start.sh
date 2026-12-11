#!/usr/bin/env bash
# Starts the box: the MCP server on 8000, and a permanent public address if ngrok is configured.
set -u

mkdir -p /tmp/pally
ROOT=/workspaces/Pally-repo

# the shell server
if ! pgrep -f 'box/server.mjs' > /dev/null; then
  nohup node "$ROOT/box/server.mjs" > /tmp/pally/server.log 2>&1 &
fi

# permanent public address: needs the secret NGROK_AUTHTOKEN (stay signed in to keep it)
if [ -n "${NGROK_AUTHTOKEN:-}" ] && [ -n "${NGROK_DOMAIN:-}" ]; then
  if ! pgrep -f 'ngrok http' > /dev/null; then
    nohup npx -y ngrok http "--authtoken=${NGROK_AUTHTOKEN}" "--domain=${NGROK_DOMAIN}" 8000 --log /tmp/pally/ngrok.log > /tmp/pally/ngrok.out 2>&1 &
  fi
fi
