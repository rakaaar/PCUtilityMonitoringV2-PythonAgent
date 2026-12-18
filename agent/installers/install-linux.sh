#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 2 ]]; then echo "Usage: sudo ./install-linux.sh <server-url> <token> [interval]"; exit 1; fi
SERVER_URL="$1"; TOKEN="$2"; INTERVAL="${3:-30}"
ROOT="/opt/pc-utility-monitor"; AGENT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
sudo mkdir -p "$ROOT"; sudo cp "$AGENT_DIR/agent.py" "$ROOT/agent.py"; sudo cp "$AGENT_DIR/requirements.txt" "$ROOT/requirements.txt"
sudo python3 -m venv "$ROOT/.venv"; sudo "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"
sudo tee /etc/systemd/system/pc-utility-monitor-agent.service >/dev/null <<UNIT
[Unit]
Description=PC Utility Monitor Agent
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
Environment="MONITOR_SERVER=$SERVER_URL"
Environment="MONITOR_TOKEN=$TOKEN"
Environment="MONITOR_INTERVAL=$INTERVAL"
ExecStart=$ROOT/.venv/bin/python $ROOT/agent.py
Restart=always
RestartSec=10
Nice=10
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=read-only
[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload; sudo systemctl enable --now pc-utility-monitor-agent
sudo systemctl --no-pager --full status pc-utility-monitor-agent
