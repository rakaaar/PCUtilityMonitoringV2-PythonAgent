# PC Utility Monitor v2.0

Cross-platform endpoint telemetry for Windows, macOS and Linux. The central server runs on Windows; the dashboard is deliberately localhost-only, while the authenticated agent ingestion API is reachable over the LAN.

## Capabilities
- CPU utilization, logical CPU count, RAM, primary fixed volume usage, uptime
- Network throughput (Mbps) calculated server-side from cumulative interface counters
- Device inventory: hostname, OS/version, architecture, IP, logged-in user, manufacturer/model
- Online/offline state (default 120s timeout)
- CPU temperature where the OS exposes sensors; high-temperature alert threshold configurable
- Telegram alerts for offline/recovery and high CPU temperature (1-hour repeat suppression)
- SQLite historical telemetry with configurable retention (default 30 days)
- 30-second lightweight agent, auto-start installers for Windows Task Scheduler, macOS launchd and Linux systemd

## 1. Server installation (Windows)
1. Install Python 3.10+ (enable Python on PATH).
2. Extract this folder to `C:\PCUtilityMonitor` or another permanent directory.
3. Copy `.env.example` to `.env`.
4. Generate a strong token, e.g. `py -c "import secrets; print(secrets.token_urlsafe(40))"`, and set it as `MONITOR_TOKEN` in `.env`.
5. Optional Telegram: create a bot with BotFather, obtain the bot token and chat ID, then fill `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
6. Run `run-server-windows.bat`. It creates a venv, installs dependencies and starts the server.
7. On the server PC, open `http://127.0.0.1:8765`.

The API binds to `0.0.0.0:8765` so agents can submit reports. The web dashboard and its read APIs reject non-loopback clients. Do not port-forward this service to the internet.

### Windows Firewall
Allow inbound TCP 8765 only from your trusted LAN/subnet. Example (adjust subnet):
```powershell
New-NetFirewallRule -DisplayName "PC Utility Monitor Agent API" -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress 192.168.1.0/24 -Action Allow
```
Ensure there is no broader conflicting inbound allow rule. Set the server PC's LAN IP as a DHCP reservation.

## 2. Agent installation
All agents require Python 3.10+ and outbound access to the server's TCP 8765 port. The agent uses `psutil` plus Python standard library. Configure server URL using the server LAN IP, not localhost.

### Windows (run PowerShell as Administrator)
Copy the `agent` folder to the client. From `agent\installers`:
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install-windows.ps1 -ServerUrl "http://192.168.1.10:8765" -Token "YOUR_MONITOR_TOKEN" -Interval 30
```
The installer creates `C:\ProgramData\PCUtilityMonitor`, a virtual environment and a SYSTEM startup scheduled task named `PCUtilityMonitorAgent`.

Check/start/stop:
```powershell
Get-ScheduledTask -TaskName PCUtilityMonitorAgent
Start-ScheduledTask -TaskName PCUtilityMonitorAgent
Stop-ScheduledTask -TaskName PCUtilityMonitorAgent
```

### macOS
Copy `agent` folder to the Mac, then:
```bash
cd agent/installers
chmod +x install-macos.sh
sudo ./install-macos.sh http://192.168.1.10:8765 YOUR_MONITOR_TOKEN 30
```
Check logs: `/var/log/pcutilitymonitor.log` and `/var/log/pcutilitymonitor.err`.

### Linux (systemd)
```bash
cd agent/installers
chmod +x install-linux.sh
sudo ./install-linux.sh http://192.168.1.10:8765 YOUR_MONITOR_TOKEN 30
```
Check: `sudo systemctl status pc-utility-monitor-agent`; logs: `sudo journalctl -u pc-utility-monitor-agent -f`.

## 3. Telegram setup
1. In Telegram, open `@BotFather`, create a bot and copy its token.
2. Send `/start` to the new bot.
3. Obtain your chat ID using a trusted Telegram bot/API method; protect the value.
4. Set both values in server `.env`, restart server.
5. Alerts include device offline, recovery and high CPU temperature. Offline check runs every 15 seconds; repeated alerts are throttled to once per hour per alert type/device.

## 4. Temperature sensor support
Temperature is best-effort, not guaranteed on every machine. Linux uses `psutil.sensors_temperatures()` where exposed by kernel/hardware. macOS and Windows often do not expose CPU temperature to Python by default; this agent reports `N/A` unless a compatible sensor provider is available. For Windows, deploy LibreHardwareMonitor as a separately reviewed/managed service and extend the agent to read its local WMI/HTTP interface. Do not assume a missing value means the CPU is cool.

## 5. Resource profile and scaling
- Sampling interval default: 30 seconds; minimum accepted: 15 seconds.
- CPU sampling blocks for only 0.15 seconds; no continuous polling loop.
- One compact JSON POST per interval; no remote shell or file collection.
- SQLite WAL and indexed history. For 150 endpoints, expected ingestion is about 5 reports/sec average.
- Default retention 30 days; adjust `MONITOR_RETENTION_DAYS` to manage database growth.

## 6. Security / operational notes
- Replace the default token before startup. Use a unique secret and keep `.env` private.
- Dashboard is localhost-only; agents use LAN API with Bearer token.
- Restrict firewall access to trusted client subnets. Do not expose port 8765 to the internet.
- This version uses HTTP on LAN. For untrusted/Wi-Fi networks, use HTTPS via a reverse proxy or VPN and rotate the token.
- Device identity is hostname; keep hostnames unique. A future release should add immutable agent IDs and per-agent credentials.
- Agent telemetry includes hostname, IP, username and hardware inventory. Inform users and follow organizational privacy policy.
- No remote control, command execution, screenshots or keylogging are included.

## 7. Troubleshooting
- No devices: verify client can reach `http://SERVER_IP:8765/api/health`, firewall, token, and agent logs.
- HTTP 401: server/client token mismatch or server token not configured.
- Dashboard 403: open it on the server itself using `http://127.0.0.1:8765`, not another PC.
- Device marked offline: ensure reports arrive within 120 seconds; adjust `MONITOR_OFFLINE_SECONDS`.
- No temperature: expected on unsupported hardware/OS sensor interfaces.

## API summary
- `GET /api/health` health check (LAN reachable)
- `POST /api/report` authenticated agent ingestion
- `GET /` dashboard (loopback only)
- `GET /api/ui/summary`, `/api/ui/inventory`, `/api/ui/history/{hostname}` (loopback only)
