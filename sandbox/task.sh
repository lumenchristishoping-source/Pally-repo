#!/usr/bin/env bash
echo "hello from the Actions runner"
uname -a
python3 --version
pip --version
curl -fsSL --max-time 20 https://api.github.com/zen || echo "no internet"
