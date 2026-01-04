# Windows IPsec Agent

Local agent for Windows devices to manage IPsec VPN tunnels through the centralized management system.

## Features

- 🔄 **Auto-sync** with central management server
- 📊 **Local UI** for device-level management
- 🔐 **Native IKEv2** integration via Windows PowerShell
- 📈 **Status reporting** back to central server
- 🛠️ **Manual tunnel control** (connect/disconnect)
- 📝 **Real-time logging**
- 🔍 **Network diagnostics** (ping, traceroute)

## Installation

### Prerequisites
- Windows 10/11 or Windows Server 2016+
- PowerShell 5.1 or later
- Administrator privileges

### Setup Steps

1. **Clone or copy agent files:**
   ```powershell
   cd C:\Users\Asus\Desktop\ipsec\agents\windows
   ```

2. **Configure environment variables:**
   Edit `src\agent_daemon.ps1` and set:
   ```powershell
   $ServerURL = "http://your-central-server:8443/api/v1/devices"
   $DeviceID = "your-device-id"
   ```

3. **Run as Administrator** (required for IPsec operations)

## Usage

### Option 1: Native Windows Forms GUI

Run the native Windows Forms application:

```powershell
cd src
.\agent_ui.ps1
```

**Features:**
- Native Windows GUI
- Real-time tunnel status
- Connect/Disconnect buttons
- Configuration editor
- System diagnostics
- Log viewer with export

### Option 2: Web-Based UI

Run the web interface:

```powershell
cd src
.\agent_ui_web.ps1
```

Then open browser: `http://localhost:5001`

**Features:**
- Modern web interface
- Responsive design
- Auto-refresh every 10 seconds
- RESTful API endpoints

### Option 3: Background Daemon Only

Run just the daemon without UI:

```powershell
cd src
.\agent_daemon.ps1
```

This will:
- Poll central server every 10 seconds
- Apply configuration changes automatically
- Report tunnel status back to server

## Architecture

```
┌─────────────────────────────────────┐
│     Windows IPsec Agent             │
├─────────────────────────────────────┤
│                                     │
│  ┌─────────────┐  ┌──────────────┐ │
│  │   Agent UI  │  │ Agent Daemon │ │
│  │  (GUI/Web)  │  │  (PowerShell)│ │
│  └──────┬──────┘  └──────┬───────┘ │
│         │                │         │
│         └────────┬───────┘         │
│                  ▼                 │
│         ┌────────────────┐         │
│         │  Native IKEv2  │         │
│         │  VPN Stack     │         │
│         └────────────────┘         │
│                                     │
└─────────────────────────────────────┘
           ▲             │
           │ Config      │ Status
           │ (GET)       │ (POST)
           └─────────────┘
        Central Management
           Server API
```

## API Endpoints (Web UI)

When running `agent_ui_web.ps1`:

- **GET /** - Main web interface
- **GET /api/system-info** - Device information (JSON)
- **GET /api/tunnels** - Current tunnel status (JSON)

## Configuration Files

### agent_daemon.ps1
Background service that polls for configuration and reports status.

**Key Variables:**
- `$ServerURL` - Central server API endpoint
- `$DeviceID` - Unique device identifier
- `$ConfigPath` - Local hash file for change detection

### agent_ui.ps1
Native Windows Forms GUI application.

**Features:**
- Dashboard with system info
- Tunnel management (connect/disconnect)
- Configuration editor
- Logs viewer with export
- Network diagnostics

### agent_ui_web.ps1
Web-based interface using HttpListener.

**Port:** 5001  
**Access:** http://localhost:5001

## Troubleshooting

### Issue: "Access Denied" or "Unauthorized"
**Solution:** Run PowerShell as Administrator

### Issue: VPN connection fails
**Solution:** 
1. Check if IPsec policy is created: `Get-VpnConnection`
2. Verify PSK matches server configuration
3. Check firewall allows UDP 500/4500

### Issue: Agent cannot connect to server
**Solution:**
1. Verify `$ServerURL` is correct
2. Check network connectivity: `Test-NetConnection -ComputerName <server-ip> -Port 8443`
3. Disable SSL verification for self-signed certs (already in code)

### Issue: UI shows "No tunnels configured"
**Solution:**
1. Click "Sync Now" to fetch latest config
2. Verify device is registered on central server
3. Check server logs for errors

## Running as Windows Service

To run the daemon as a Windows Service:

1. **Install NSSM** (Non-Sucking Service Manager):
   ```powershell
   choco install nssm
   ```

2. **Install service:**
   ```powershell
   nssm install IPsecAgent "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" "-ExecutionPolicy Bypass -File C:\Users\Asus\Desktop\ipsec\agents\windows\src\agent_daemon.ps1"
   ```

3. **Start service:**
   ```powershell
   nssm start IPsecAgent
   ```

4. **Check status:**
   ```powershell
   nssm status IPsecAgent
   ```

## Manual VPN Commands

### Connect to tunnel:
```powershell
rasdial "tunnel-name"
```

### Disconnect:
```powershell
rasdial "tunnel-name" /disconnect
```

### Check status:
```powershell
Get-VpnConnection -Name "tunnel-name"
```

### View IPsec SAs:
```powershell
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA
```

## Security Notes

- PSK stored in plain text (use certificates in production)
- SSL verification disabled for development (enable for production)
- Requires Administrator privileges for VPN operations
- Logs may contain sensitive information

## Screenshots

### Native GUI (agent_ui.ps1)
- Dashboard tab with device info and statistics
- Tunnels list with connect/disconnect buttons
- Logs viewer with real-time updates
- Configuration editor
- Network diagnostics tools

### Web UI (agent_ui_web.ps1)
- Modern responsive web interface
- Auto-refreshing tunnel status
- System information dashboard
- Connectivity testing

## Support

For issues or questions:
- Check logs in UI or console output
- Review central server logs
- Verify network connectivity
- Ensure PowerShell execution policy allows scripts

## License

[Include your license information here]
