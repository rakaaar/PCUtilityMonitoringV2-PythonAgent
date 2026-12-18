# Deployment checklist

- [ ] Assign server a static DHCP reservation.
- [ ] Generate and configure a strong `MONITOR_TOKEN`.
- [ ] Configure optional Telegram credentials.
- [ ] Start server and verify `http://127.0.0.1:8765`.
- [ ] Allow TCP 8765 from the managed LAN subnet only.
- [ ] Test `/api/health` from one client.
- [ ] Install one Windows, one macOS and one Linux agent as pilot.
- [ ] Confirm inventory and telemetry in dashboard.
- [ ] Reboot each pilot client and confirm auto-start.
- [ ] Test offline alert by stopping the agent.
- [ ] Test temperature alert only on hardware with supported sensors.
- [ ] Roll out to remaining endpoints in batches.
- [ ] Back up `data/monitor.db` and `.env` securely.
