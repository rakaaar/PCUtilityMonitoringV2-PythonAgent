#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 2 ]]; then echo "Usage: sudo ./install-macos.sh <server-url> <token> [interval]"; exit 1; fi
SERVER_URL="$1"; TOKEN="$2"; INTERVAL="${3:-30}"
ROOT="/usr/local/lib/pc-utility-monitor"; AGENT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
sudo mkdir -p "$ROOT"; sudo cp "$AGENT_DIR/agent.py" "$ROOT/agent.py"; sudo cp "$AGENT_DIR/requirements.txt" "$ROOT/requirements.txt"
sudo python3 -m venv "$ROOT/.venv"; sudo "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"
sudo mkdir -p /Library/LaunchDaemons
sudo tee /Library/LaunchDaemons/com.local.pcutilitymonitor.agent.plist >/dev/null <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.local.pcutilitymonitor.agent</string>
<key>ProgramArguments</key><array><string>$ROOT/.venv/bin/python</string><string>$ROOT/agent.py</string></array>
<key>EnvironmentVariables</key><dict><key>MONITOR_SERVER</key><string>$SERVER_URL</string><key>MONITOR_TOKEN</key><string>$TOKEN</string><key>MONITOR_INTERVAL</key><string>$INTERVAL</string></dict>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>StandardOutPath</key><string>/var/log/pcutilitymonitor.log</string><key>StandardErrorPath</key><string>/var/log/pcutilitymonitor.err</string>
</dict></plist>
PLIST
sudo chmod 644 /Library/LaunchDaemons/com.local.pcutilitymonitor.agent.plist
sudo launchctl bootout system/com.local.pcutilitymonitor.agent 2>/dev/null || true
sudo launchctl bootstrap system /Library/LaunchDaemons/com.local.pcutilitymonitor.agent.plist
sudo launchctl enable system/com.local.pcutilitymonitor.agent
 echo 'Agent installed. Check: sudo launchctl print system/com.local.pcutilitymonitor.agent'
