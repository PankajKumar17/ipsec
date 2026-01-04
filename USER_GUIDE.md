# Unified IPsec Solution - Complete User Guide

## 📋 Table of Contents
- [System Overview](#system-overview)
- [Central Management Dashboard](#central-management-dashboard)
- [REST API Reference](#rest-api-reference)
- [Linux Agent UI](#linux-agent-ui)
- [Windows Agent UI](#windows-agent-ui)
- [Quick Start](#quick-start)

---

## 🏗️ System Overview

The Unified IPsec Solution provides centralized management for IPsec VPN tunnels across Windows, Linux, and macOS platforms through:

1. **Central Management Dashboard** - Web-based control center (Flask)
2. **REST API** - Programmatic access and agent communication
3. **Platform Agents** - Native GUI applications for each OS
   - Linux: Python/Tkinter agent with StrongSwan integration
   - Windows: PowerShell/WinForms agent with native IPsec
   - macOS: Swift agent (coming soon)

---

## 🌐 Central Management Dashboard

### Access
- **URL**: `http://SERVER-IP:8443`
- **Default Credentials**: admin / admin123

### Features

#### 1. **Device Management**
- View all registered devices (Windows, Linux, macOS)
- Monitor device status (Online/Offline)
- Track device IP addresses and hostnames
- View last seen timestamps
- Filter by OS type and status

#### 2. **Tunnel Management**
- Create IPsec tunnels between devices
- Configure tunnel parameters:
  - **Local/Remote endpoints** (IP addresses, subnets)
  - **IPsec modes**: ESP Tunnel, ESP Transport, AH Tunnel, AH Transport
  - **Encryption**: AES-128, AES-192, AES-256, 3DES
  - **Integrity**: SHA-1, SHA-256, SHA-384, SHA-512, MD5
  - **DH Groups**: modp1024, modp1536, modp2048, modp3072, modp4096
  - **Pre-Shared Keys (PSK)** for authentication
- Start/Stop tunnels remotely
- View tunnel status and statistics
- Auto-generate configurations for agents

#### 3. **Policy Management**
- Define security policies
- Apply policies across multiple devices
- Template-based policy creation
- Policy compliance monitoring

#### 4. **Certificate Management**
- Generate CA and device certificates
- Certificate lifecycle management
- Key pair generation
- Certificate revocation

#### 5. **Monitoring Dashboard**
- Real-time tunnel status
- Network traffic statistics
- Device health metrics
- Historical performance data
- Grafana-style visualizations

#### 6. **System Logs**
- Centralized logging from all agents
- Filter by device, severity, timestamp
- Search and export capabilities
- Audit trail for configuration changes

### Navigation
```
Dashboard
├── Home (Overview & Statistics)
├── Devices (Device Registry)
├── Tunnels (Tunnel Configuration)
├── Policies (Security Policies)
├── Certificates (PKI Management)
├── Monitoring (Real-time Metrics)
├── Logs (System & Audit Logs)
└── Settings (System Configuration)
```

---

## 🔌 REST API Reference

Base URL: `http://SERVER-IP:8443/api/v1`

### Authentication
```bash
# Login
POST /auth/login
{
  "username": "admin",
  "password": "admin123"
}
# Returns: {"access_token": "...", "refresh_token": "..."}

# Use token in headers
Authorization: Bearer <access_token>
```

### Device Endpoints

#### Register Device
```bash
POST /devices
{
  "id": "uuid-device-id",
  "name": "hostname",
  "hostname": "computer-name",
  "os_type": "LINUX|WINDOWS|MACOS",
  "ip_address": "192.168.1.100",
  "description": "Device description"
}
# Returns: 201 Created
```

#### Get All Devices
```bash
GET /devices
# Returns: {"status": "success", "devices": [...]}
```

#### Get Device by ID
```bash
GET /devices/{device_id}
# Returns: {"status": "success", "device": {...}}
```

#### Get Device Configuration
```bash
GET /devices/{device_id}/config
# Returns: {"config_text": "swanctl.conf content..."}
```

#### Update Device Status
```bash
PUT /devices/{device_id}/status
{
  "status": "CONNECTED|DISCONNECTED|ERROR"
}
```

### Tunnel Endpoints

#### Create Tunnel
```bash
POST /tunnels
{
  "name": "tunnel-name",
  "device_id": "source-device-id",
  "local_address": "192.168.1.100",
  "local_subnet": "192.168.1.0/24",
  "remote_gateway": "192.168.2.100",
  "remote_subnet": "192.168.2.0/24",
  "ipsec_mode": "esp-tunnel",
  "encryption_algorithm": "aes256",
  "integrity_algorithm": "sha256",
  "dh_group": "modp2048",
  "psk": "your-pre-shared-key",
  "auto_start": true
}
# Returns: 201 Created
```

#### Get All Tunnels
```bash
GET /tunnels
# Returns: {"status": "success", "tunnels": [...]}
```

#### Get Tunnel by ID
```bash
GET /tunnels/{tunnel_id}
# Returns: {"status": "success", "tunnel": {...}}
```

#### Start/Stop Tunnel
```bash
POST /tunnels/{tunnel_id}/start
POST /tunnels/{tunnel_id}/stop
```

#### Delete Tunnel
```bash
DELETE /tunnels/{tunnel_id}
```

### Monitoring Endpoints

#### Get Device Statistics
```bash
GET /monitoring/devices/{device_id}/stats
# Returns: CPU, memory, network metrics
```

#### Get Tunnel Metrics
```bash
GET /monitoring/tunnels/{tunnel_id}/metrics
# Returns: Bytes in/out, packets, latency
```

#### System Health
```bash
GET /health
# Returns: {"status": "healthy", "service": "...", "version": "..."}
```

### Policy Endpoints

#### Create Policy
```bash
POST /policies
{
  "name": "policy-name",
  "description": "Policy description",
  "rules": [...],
  "target_devices": ["device-id-1", "device-id-2"]
}
```

#### Get All Policies
```bash
GET /policies
```

---

## 🐧 Linux Agent UI

### Overview
Python/Tkinter GUI application for managing StrongSwan IPsec on Linux systems.

### Installation
```bash
# Install dependencies
sudo apt install -y python3-tk strongswan strongswan-pki

# Run agent (requires sudo)
cd agents/linux/src
sudo python3 agent_ui.py
```

### Features

#### Tab 1: Dashboard 📊
**Purpose**: Monitor service and tunnel status

**Service Status Section**:
- Shows StrongSwan service state (Running/Stopped)
- Detects service name automatically (strongswan-starter/strongswan/ipsec)
- Service control buttons:
  - **Start Service**: Starts StrongSwan and loads configurations
  - **Stop Service**: Stops all tunnels and daemon
  - **Restart Service**: Full restart with config reload
  - **Sync with Central**: Fetch configuration from dashboard

**Active Tunnels Table**:
- **Connection Name**: Tunnel identifier
- **Remote IP**: Peer gateway address
- **Virtual IP/Local TS**: Local traffic selector or virtual IP
- **Bytes In**: Received traffic counter
- **Bytes Out**: Transmitted traffic counter
- Auto-refreshes every 10 seconds

**Key Actions**:
- Click "Refresh Now" for immediate update
- Click "Sync with Central" to download configuration from server

#### Tab 2: Configuration ⚙️
**Purpose**: Edit StrongSwan configuration files

**Features**:
- Live editor for `/etc/swanctl/swanctl.conf`
- Syntax highlighting (monospace font)
- **Reload File**: Discard changes and reload from disk
- **Save & Apply**: Write changes and apply with `swanctl --load-all`

**Configuration Format**:
```conf
connections {
    tunnel-name {
        version = 2
        local_addrs = 192.168.1.100
        remote_addrs = 192.168.2.100
        
        local {
            auth = psk
        }
        remote {
            auth = psk
        }
        
        children {
            child-sa {
                local_ts = 192.168.1.0/24
                remote_ts = 192.168.2.0/24
                esp_proposals = aes256-sha256-modp2048
            }
        }
    }
}

secrets {
    ike-psk {
        id = 192.168.1.100
        secret = "your-pre-shared-key"
    }
}
```

#### Tab 3: Logs 📝
**Purpose**: View StrongSwan system logs

**Controls**:
- **Lines dropdown**: 50, 100, 200, 500, 1000 lines
- **Filter field**: Search logs by keyword (case-insensitive)
- **Auto-Refresh toggle**: Enable/disable 5-second auto-refresh
- **Refresh Now**: Manual refresh button

**Log Source**: `journalctl -u strongswan-starter`

**Use Cases**:
- Debug connection issues
- Monitor IKE negotiations
- Track tunnel establishment
- View error messages

#### Tab 4: Diagnostics 🔧
**Purpose**: Network troubleshooting tools

**Ping Tool**:
- Enter target IP address
- Click "Ping" to send 4 ICMP echo requests
- View RTT, packet loss statistics
- Test connectivity through tunnel

**Traceroute Tool**:
- Enter target IP address
- Click "Traceroute" to map network path
- Shows hop-by-hop route to destination
- Uses `traceroute` or `tracepath` command

**Output Area**: Scrollable console showing command results

### Auto Features

#### Automatic Device Registration
On startup, agent:
1. Detects hostname and IP address
2. Generates/loads persistent Device ID
3. Registers with central server at `http://SERVER:8443/api/v1/devices`
4. Sends OS type: LINUX

#### Auto-Create Tunnels
3 seconds after registration:
1. Fetches list of all devices from server
2. Creates tunnels to other active devices automatically
3. Uses naming convention: `Linux-to-{DeviceName}`
4. Applies default IPsec parameters

#### Status Reporting
Agent periodically reports tunnel status back to server:
- Status: CONNECTED (if any tunnel ESTABLISHED)
- Status: DISCONNECTED (if no active tunnels)

### Troubleshooting

**Issue**: "This application should be run with sudo"
- **Solution**: Run as root: `sudo python3 agent_ui.py`

**Issue**: Service not detected
- **Solution**: Install StrongSwan: `sudo apt install strongswan`

**Issue**: Cannot sync with server
- **Solution**: Check server URL in code (CENTRAL_SERVER_URL), ensure dashboard is running

---

## 🪟 Windows Agent UI

### Overview
PowerShell/Windows Forms GUI application for managing native Windows IPsec.

### Installation
```powershell
# Run as Administrator
cd agents\windows\src
powershell -ExecutionPolicy Bypass -File agent_ui.ps1
```

### Features

#### Tab 1: Dashboard 📊
**Purpose**: Overview of agent and tunnel status

**Device Information Group**:
- **Device ID**: Persistent UUID stored in `device_id.txt`
- **Hostname**: Computer name
- **IP Address**: Primary network adapter IP

**Agent Status Group**:
- **Status**: Running/Stopped
- **Uptime**: Time since agent started
- **Server Connection**: Connection state to central dashboard
- **Last Sync**: Timestamp of last successful sync

**Tunnels Group**:
- Table showing all configured tunnels
- Columns: Name, Status, Remote IP, Local Subnet, Remote Subnet
- Status indicators: 🟢 Active, 🔴 Inactive, 🟡 Connecting

**Actions**:
- **Register with Server**: Manual device registration
- **Sync Tunnels**: Fetch tunnel configs from dashboard
- **Refresh**: Update display

#### Tab 2: IPsec Policies 🛡️
**Purpose**: Manage Windows IPsec policies (netsh ipsec)

**Features**:
- List all IPsec policies
- View policy details (filter lists, filter actions)
- **Create Policy**: Wizard-based policy creation
- **Assign/Unassign**: Activate/deactivate policies
- **Delete Policy**: Remove policy from system

**Policy Components**:
- **Filter Lists**: Define traffic to protect
- **Filter Actions**: Encryption/integrity algorithms
- **Rules**: Combine filters and actions

**Commands Used**:
```powershell
netsh ipsec static show policy all
netsh ipsec static add policy name="PolicyName"
netsh ipsec static set policy name="PolicyName" assign=yes
```

#### Tab 3: WFP Rules 🔥
**Purpose**: Manage Windows Filtering Platform rules

**Features**:
- List WFP IPsec rules
- View rule details (source/dest IP, ports, protocols)
- **Add Rule**: Create new WFP IPsec rule
- **Enable/Disable**: Toggle rule state
- **Delete Rule**: Remove rule

**PowerShell Commands**:
```powershell
Get-NetIPsecRule
New-NetIPsecRule -DisplayName "RuleName" `
    -InboundSecurity Require `
    -OutboundSecurity Require `
    -RemoteAddress 192.168.2.100
```

#### Tab 4: Tunnels 🌐
**Purpose**: Create and manage custom Wintun-based tunnels

**Features**:
- **Create Tunnel**: Setup point-to-point VPN
  - Local IP address
  - Remote gateway
  - Local/Remote subnets
  - Encryption settings
  - PSK authentication

**Custom Tunnel Implementation**:
- Uses Wintun virtual adapter
- Implements ESP tunnel mode
- Real-time packet encryption
- Traffic statistics

**Tunnel Operations**:
- **Start**: Initialize tunnel, create virtual interface
- **Stop**: Tear down tunnel, remove interface
- **Status**: View connection state and stats

#### Tab 5: Logs 📝
**Purpose**: View agent activity logs

**Features**:
- Real-time log viewer
- Filter by level: INFO, WARNING, ERROR
- Search capability
- **Clear Logs**: Reset log buffer
- **Export**: Save logs to file

**Log Categories**:
- Device registration events
- Tunnel creation/deletion
- Policy changes
- Sync operations
- Errors and warnings

#### Tab 6: Settings ⚙️
**Purpose**: Configure agent behavior

**Settings**:
- **Server URL**: Central dashboard address
  - Default: `http://localhost:8443/api/v1/devices`
- **Device Name**: Override hostname
- **Auto-Register**: Enable/disable automatic registration
- **Auto-Start Tunnels**: Automatically start configured tunnels
- **Sync Interval**: Frequency for config sync (seconds)
- **Log Level**: Verbosity (DEBUG, INFO, WARN, ERROR)

**Actions**:
- **Save Settings**: Persist to configuration file
- **Reset to Defaults**: Restore original settings
- **Test Connection**: Verify server connectivity

### Windows-Specific Features

#### Native IPsec Integration
- Uses Windows built-in IPsec stack
- Integrates with Windows Firewall
- Supports IKEv1/IKEv2 protocols
- Certificate store integration

#### WFP (Windows Filtering Platform)
- Granular traffic control
- Application-level filtering
- Connection security rules
- Mandatory encryption enforcement

#### Wintun Virtual Adapter
- High-performance kernel driver
- Point-to-point tunnel mode
- Custom encryption implementation
- Minimal latency overhead

### Troubleshooting

**Issue**: "Run as Administrator required"
- **Solution**: Right-click PowerShell → Run as Administrator

**Issue**: IPsec policies not showing
- **Solution**: Enable IPsec Policy Agent service:
  ```powershell
  Start-Service PolicyAgent
  ```

**Issue**: Cannot connect to server
- **Solution**: Check Windows Firewall, ensure port 8443 is allowed

---

## 🚀 Quick Start

### 1. Deploy Central Dashboard
```bash
# Extract deployment package
unzip ipsec-dashboard-complete.zip -d /opt/ipsec-dashboard
cd /opt/ipsec-dashboard

# Start containers
docker-compose -f docker-compose-ready.yml up -d

# Verify
curl http://localhost:8443/health
```

### 2. Setup Linux Agent
```bash
# Install StrongSwan
sudo apt update
sudo apt install -y strongswan strongswan-pki python3-tk

# Configure central server IP
cd agents/linux/src
# Edit CENTRAL_SERVER_URL in agent_ui.py

# Run agent
sudo python3 agent_ui.py
```

### 3. Setup Windows Agent
```powershell
# Run as Administrator
cd agents\windows\src

# Update server URL if needed
# Edit $Script:ServerURL in agent_ui.ps1

# Launch agent
powershell -ExecutionPolicy Bypass -File agent_ui.ps1
```

### 4. Create Your First Tunnel

**Via Dashboard**:
1. Open `http://SERVER-IP:8443`
2. Login (admin/admin123)
3. Navigate to **Devices** → Verify both agents registered
4. Go to **Tunnels** → Click "Create Tunnel"
5. Fill in tunnel parameters
6. Click "Create" → Config pushed to agents automatically

**Via Linux Agent**:
1. Click **"Sync with Central"** on Dashboard tab
2. Configuration downloads and applies automatically
3. Tunnel appears in Active Tunnels table

**Via Windows Agent**:
1. Click **"Sync Tunnels"** on Dashboard tab
2. Tunnels appear in Tunnels table
3. Click **"Start"** next to tunnel name

### 5. Verify Connectivity
```bash
# From Linux
ping 192.168.2.100  # Remote subnet

# Check tunnel status
sudo swanctl --list-sas
```

```powershell
# From Windows
Test-Connection 192.168.1.100  # Remote subnet

# Check IPsec status
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA
```

---

## 📊 Architecture Diagram

```
┌─────────────────────────────────────────────┐
│      Central Management Dashboard           │
│  (Flask Web App + PostgreSQL + Redis)       │
│          Port: 8443                          │
└─────────────┬───────────────────────────────┘
              │
              │ REST API
              │
    ┌─────────┼─────────┐
    │                   │
    ▼                   ▼
┌───────────┐       ┌──────────┐
│  Linux    │       │ Windows  │
│  Agent    │◄─────►│  Agent   │
│  (GUI)    │       │  (GUI)   │
└───────────┘       └──────────┘
    │                   │
    │ IPsec Tunnel      │
    └───────────────────┘
```

---

## 🔒 Security Notes

1. **Change Default Credentials**: Update admin password immediately
2. **Use Strong PSKs**: Generate cryptographically random pre-shared keys
3. **Enable HTTPS**: Use reverse proxy (nginx/Apache) with SSL certificates
4. **Firewall Rules**: Restrict access to port 8443
5. **Certificate-Based Auth**: Prefer certificates over PSK in production
6. **Regular Updates**: Keep StrongSwan and system packages updated

---

## 📖 Additional Resources

- **API_INTEGRATION_GUIDE.md**: Detailed API documentation
- **QUICK_START_GUIDE.md**: Step-by-step deployment guide
- **IPSEC_SETUP_GUIDE.md**: IPsec configuration reference
- **LINUX_SETUP_GUIDE.md**: Linux-specific deployment
- **WIRESHARK_CAPTURE_GUIDE.md**: Packet capture and analysis

---

## 🐛 Support

For issues and questions:
1. Check agent logs (Logs tab)
2. Verify dashboard health: `http://SERVER:8443/health`
3. Test network connectivity between hosts
4. Review firewall rules (UDP 500, 4500, ESP protocol)
5. Examine IPsec logs: `journalctl -u strongswan` (Linux) or Event Viewer (Windows)

---

**Version**: 1.0.0  
**Last Updated**: January 2026
