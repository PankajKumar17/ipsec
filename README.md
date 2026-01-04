# Unified Cross-Platform IPsec Solution

A comprehensive, production-ready IPsec VPN management system with centralized control and native GUI agents for Windows, Linux, and macOS platforms.

## 🎯 Overview

This solution provides **centralized management** of IPsec VPN tunnels with intuitive graphical interfaces for each platform. Network administrators can:

- ✅ Manage all devices from a single web dashboard
- ✅ Deploy IPsec tunnels with automatic configuration
- ✅ Monitor tunnel status and traffic statistics in real-time
- ✅ Use native GUI applications on each platform (no CLI required)
- ✅ Automate device registration and tunnel creation
- ✅ Support all IPsec modes and encryption algorithms

## 🚀 Quick Links

- **[User Guide](USER_GUIDE.md)** - Complete documentation for all UIs and APIs
- **[Quick Start Guide](QUICK_START_GUIDE.md)** - Step-by-step deployment
- **[API Integration Guide](API_INTEGRATION_GUIDE.md)** - REST API reference
- **[IPsec Setup Guide](IPSEC_SETUP_GUIDE.md)** - Configuration details

## ✨ Key Features

### Central Management Dashboard (Web UI)
- 🌐 **Device Management**: View and manage all registered devices
- 🔗 **Tunnel Management**: Create, configure, and monitor IPsec tunnels
- 🛡️ **Policy Management**: Define and apply security policies
- 📜 **Certificate Management**: PKI infrastructure with auto-generation
- 📊 **Real-Time Monitoring**: Live traffic statistics and tunnel status
- 📝 **Centralized Logging**: System-wide logs with filtering and search

### Platform Agents (Native GUIs)
- 🐧 **Linux Agent**: Python/Tkinter GUI with StrongSwan integration
- 🪟 **Windows Agent**: PowerShell/WinForms GUI with native IPsec
- 🍎 **macOS Agent**: Swift-based GUI (coming soon)
- 🔄 **Auto-Registration**: Agents register automatically on startup
- 🔧 **Configuration Sync**: Download configs from central dashboard
- 📊 **Built-in Diagnostics**: Ping, traceroute, and log viewers

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│              Central Management Dashboard (Port 8443)               │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│  │  Web UI      │  │  REST API    │  │  PostgreSQL  │             │
│  │  (Flask)     │  │  (v1)        │  │  Database    │             │
│  └──────────────┘  └──────────────┘  └──────────────┘             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│  │  Devices     │  │  Tunnels     │  │  Policies    │             │
│  │  Management  │  │  Management  │  │  & Certs     │             │
│  └──────────────┘  └──────────────┘  └──────────────┘             │
│                                                                      │
│  Docker Compose: Flask + PostgreSQL + Redis                         │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
                               │ REST API (JSON)
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
        ▼                      ▼                      ▼
┌────────────────┐     ┌────────────────┐     ┌────────────────┐
│ Windows Agent  │     │  Linux Agent   │     │  macOS Agent   │
│    (GUI)       │◄───►│    (GUI)       │     │  (Coming Soon) │
├────────────────┤     ├────────────────┤     └────────────────┘
│ PowerShell +   │     │ Python +       │
│ WinForms UI    │     │ Tkinter UI     │
├────────────────┤     ├────────────────┤
│ Native IPsec + │     │ StrongSwan +   │
│ WFP + Wintun   │     │ swanctl        │
└────────────────┘     └────────────────┘
        │                      │
        └──────────────────────┘
          IPsec Tunnel (ESP)
```

**Key Components**:
- **Dashboard**: Flask web app with PostgreSQL and Redis
- **Agents**: Native GUI apps with platform-specific IPsec implementations
- **Communication**: RESTful API for config sync and status reporting

## 🚀 Quick Start

### Option 1: Docker Deployment (Recommended)

**Prerequisites**: Docker and Docker Compose installed

```bash
# 1. Navigate to central management directory
cd central-management

# 2. Start the dashboard (includes PostgreSQL + Redis + Flask)
docker-compose -f docker-compose-ready.yml up -d

# 3. Verify services are running
docker ps
curl http://localhost:8443/health

# 4. Access dashboard
open http://localhost:8443
# Default login: admin / admin123
```

**Dashboard is now running at**: `http://localhost:8443`

### Option 2: Development Setup

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Setup database
cd central-management
python database/setup_db.py

# 3. Start Flask app
python app.py

# 4. Access at http://localhost:8443
```

### Deploy Platform Agents

#### Linux Agent
```bash
# Install dependencies
sudo apt update
sudo apt install -y strongswan strongswan-pki python3-tk

# Run agent GUI
cd agents/linux/src
sudo python3 agent_ui.py

# Agent will:
# - Auto-register with central dashboard
# - Display Device ID in window title
# - Fetch tunnel configurations automatically
```

#### Windows Agent
```powershell
# Run as Administrator
cd agents\windows\src
powershell -ExecutionPolicy Bypass -File agent_ui.ps1

# Agent will:
# - Generate persistent Device ID
# - Register with central server
# - Display GUI for tunnel management
```

### Create Your First Tunnel

**Method 1: Via Dashboard (Easiest)**
1. Open dashboard: `http://localhost:8443`
2. Go to **Devices** → Verify agents are registered
3. Go to **Tunnels** → Click "Create Tunnel"
4. Fill in:
   - Name: `site-to-site`
   - Device: Select source device
   - Local Address: `192.168.1.100`
   - Remote Gateway: `192.168.2.100`
   - Encryption: `aes256`
   - Integrity: `sha256`
   - PSK: `YourSecretKey123!`
5. Click **Create** → Configuration pushed to agents

**Method 2: Via Agent (Quick Sync)**
1. Open Linux agent GUI
2. Click **"Sync with Central"** on Dashboard tab
3. Configuration downloads and applies automatically
4. Tunnel appears in "Active Tunnels" table

**Method 3: Via API**
```bash
curl -X POST http://localhost:8443/api/v1/tunnels \
  -H "Content-Type: application/json" \
  -d '{
    "name": "site-to-site",
    "device_id": "YOUR-DEVICE-ID",
    "local_address": "192.168.1.100",
    "remote_gateway": "192.168.2.100",
    "encryption_algorithm": "aes256",
    "integrity_algorithm": "sha256",
    "psk": "YourSecretKey123!"
  }'
```

### Verify Connectivity

```bash
# From Linux
sudo swanctl --list-sas  # View active tunnels
ping 192.168.2.100       # Test connectivity

# From Windows
Get-NetIPsecMainModeSA   # View IKE SAs
Test-Connection 192.168.1.100  # Test connectivity
```

## 📚 Documentation

- **[USER_GUIDE.md](USER_GUIDE.md)** - Complete guide covering:
  - Central Management Dashboard (all features explained)
  - REST API Reference (20+ endpoints with examples)
  - Linux Agent UI (4 tabs: Dashboard, Config, Logs, Diagnostics)
  - Windows Agent UI (6 tabs: Dashboard, Policies, WFP, Tunnels, Logs, Settings)
  - Quick Start tutorial

- **[QUICK_START_GUIDE.md](QUICK_START_GUIDE.md)** - Step-by-step deployment guide

- **[API_INTEGRATION_GUIDE.md](API_INTEGRATION_GUIDE.md)** - API developer reference

- **[IPSEC_SETUP_GUIDE.md](IPSEC_SETUP_GUIDE.md)** - IPsec configuration reference

- **[LINUX_SETUP_GUIDE.md](LINUX_SETUP_GUIDE.md)** - Linux-specific deployment

- **[WIRESHARK_CAPTURE_GUIDE.md](WIRESHARK_CAPTURE_GUIDE.md)** - Network packet analysis

## 🖥️ Platform Support

| Platform | OS Versions | IPsec Backend | GUI Framework | Status |
|----------|-------------|---------------|---------------|--------|
| **Linux** | Ubuntu 20.04+, Debian 11+, RHEL 8+ | StrongSwan | Python/Tkinter | ✅ Production |
| **Windows** | Windows 10/11, Server 2019+ | Native IPsec | PowerShell/WinForms | ✅ Production |
| **macOS** | macOS 11+ | Native IPsec | Swift/AppKit | 🚧 Coming Soon |

## 🔐 IPsec Modes Supported

| Mode | Protocol | Description | Use Case |
|------|----------|-------------|----------|
| **ESP Tunnel** | 50 | Encrypts entire IP packet, adds new header | Site-to-site VPNs |
| **ESP Transport** | 50 | Encrypts only payload, preserves IP header | End-to-end encryption |
| **AH Tunnel** | 51 | Authentication only, new IP header | Integrity without encryption |
| **AH Transport** | 51 | Authentication only, original header | Lightweight auth |
| **ESP+AH** | 50+51 | Combined encryption and authentication | Maximum security |

## 🔒 Cryptographic Options

### Encryption Algorithms
- **AES**: 128-bit, 192-bit, 256-bit (CBC/GCM modes)
- **3DES**: Legacy support (168-bit)
- **ChaCha20-Poly1305**: Modern AEAD cipher

### Integrity Algorithms
- **SHA-2 Family**: SHA-256, SHA-384, SHA-512 (recommended)
- **SHA-1**: Legacy support (deprecated)
- **MD5**: Legacy support (not recommended)

### Key Exchange (IKE)
- **IKEv2**: Preferred (faster, more secure)
- **IKEv1**: Legacy support
- **DH Groups**: modp1024, modp1536, modp2048, modp3072, modp4096

### Authentication Methods
- **Pre-Shared Key (PSK)**: Simple deployment
- **X.509 Certificates**: Enterprise PKI
- **EAP**: Extensible Authentication Protocol

## 🔌 REST API Quick Reference

**Base URL**: `http://SERVER-IP:8443/api/v1`

### Device Management
```bash
# Register device
POST /devices
{
  "id": "device-uuid",
  "name": "hostname",
  "os_type": "LINUX|WINDOWS|MACOS",
  "ip_address": "192.168.1.100"
}

# Get all devices
GET /devices

# Get device config (StrongSwan format)
GET /devices/{device_id}/config
```

### Tunnel Management
```bash
# Create tunnel
POST /tunnels
{
  "name": "tunnel-name",
  "device_id": "source-device-id",
  "local_address": "192.168.1.100",
  "remote_gateway": "192.168.2.100",
  "ipsec_mode": "esp-tunnel",
  "encryption_algorithm": "aes256",
  "integrity_algorithm": "sha256",
  "psk": "secret-key"
}

# Get all tunnels
GET /tunnels

# Start/Stop tunnel
POST /tunnels/{tunnel_id}/start
POST /tunnels/{tunnel_id}/stop
```

### Monitoring
```bash
# Health check
GET /health
# Returns: {"status": "healthy", "service": "...", "version": "1.0.0"}

# Device statistics
GET /monitoring/devices/{device_id}/stats

# Tunnel metrics
GET /monitoring/tunnels/{tunnel_id}/metrics
```

**Full API Documentation**: See [API_INTEGRATION_GUIDE.md](API_INTEGRATION_GUIDE.md)

## 📁 Project Structure

```
unified-ipsec-solution/
├── central-management/          # Central Management Dashboard
│   ├── app.py                   # Flask application entry point
│   ├── wsgi.py                  # WSGI server configuration
│   ├── config.yaml              # Server configuration
│   ├── docker-compose-ready.yml # Production Docker deployment
│   ├── api/                     # REST API endpoints
│   │   ├── auth.py              # Authentication
│   │   ├── devices.py           # Device management
│   │   ├── tunnels.py           # Tunnel management
│   │   ├── policies.py          # Policy management
│   │   ├── certificates.py      # Certificate management
│   │   └── monitoring.py        # Metrics and monitoring
│   ├── models/                  # Database models
│   ├── services/                # Business logic
│   ├── database/                # Database schema
│   └── utils/                   # Helper utilities
│
├── agents/                      # Platform-specific agents
│   ├── linux/                   # Linux agent
│   │   ├── src/
│   │   │   ├── agent_ui.py      # Tkinter GUI application
│   │   │   ├── main.py          # CLI entry point
│   │   │   ├── strongswan_manager.py
│   │   │   ├── vici_client.py   # StrongSwan VICI API
│   │   │   └── xfrm_interface.py
│   │   ├── config/
│   │   │   └── config.yaml
│   │   └── service/
│   │       └── ipsec-agent.service
│   │
│   ├── windows/                 # Windows agent
│   │   ├── src/
│   │   │   ├── agent_ui.ps1     # WinForms GUI application
│   │   │   ├── main.py          # Python entry point
│   │   │   ├── tunnel_manager.py
│   │   │   ├── wfp_manager.py   # Windows Filtering Platform
│   │   │   ├── policy_manager.py
│   │   │   └── certificate_store.py
│   │   ├── config/
│   │   │   └── config.yaml
│   │   ├── installer/
│   │   │   └── installer.iss
│   │   └── service/
│   │       └── windows_service.py
│   │
│   └── macos/                   # macOS agent (coming soon)
│       └── src/
│
├── database/                    # Database schemas
│   └── schema.sql               # PostgreSQL schema
│
├── scripts/                     # Utility scripts
│   ├── backup.sh
│   ├── build.sh
│   ├── deploy.sh
│   └── health-check.sh
│
├── tests/                       # Test suite
│   ├── test_agents.py
│   └── test_api.py
│
├── USER_GUIDE.md               # Complete user documentation
├── README.md                   # This file
├── QUICK_START_GUIDE.md        # Deployment guide
├── API_INTEGRATION_GUIDE.md    # API documentation
├── IPSEC_SETUP_GUIDE.md        # IPsec configuration
├── LINUX_SETUP_GUIDE.md        # Linux-specific guide
├── WIRESHARK_CAPTURE_GUIDE.md  # Network debugging
├── LICENSE                     # MIT License
├── requirements.txt            # Python dependencies
├── setup.py                    # Package setup
└── docker-compose.yml          # Docker deployment (root)
```

## 🔒 Security Best Practices

### Production Deployment Checklist
- ✅ **Change default credentials** (admin/admin123)
- ✅ **Use strong PSKs** (minimum 20 characters, random)
- ✅ **Enable HTTPS** (use reverse proxy with SSL certificates)
- ✅ **Configure firewall rules**:
  - Allow UDP 500 (IKE)
  - Allow UDP 4500 (NAT-T)
  - Allow ESP protocol (IP protocol 50)
  - Restrict dashboard access to trusted networks
- ✅ **Use certificate-based authentication** (prefer over PSK)
- ✅ **Regular updates** (keep StrongSwan and OS packages current)
- ✅ **Secure SECRET_KEY** (change in docker-compose-ready.yml)
- ✅ **Database backups** (automated PostgreSQL backups)
- ✅ **Monitor logs** (centralized logging and alerting)

### Network Requirements
- **UDP 500**: IKE (Internet Key Exchange)
- **UDP 4500**: NAT-T (NAT Traversal)
- **IP Protocol 50**: ESP (Encapsulating Security Payload)
- **IP Protocol 51**: AH (Authentication Header) - if used
- **TCP 8443**: Dashboard access (restrict to admin networks)

### Certificate Management
- CA certificates stored in `/etc/ipsec/ca-cert.pem`
- Device certificates auto-generated or imported
- Certificate revocation supported (CRL/OCSP)
- 90-day rotation recommended

## 🛠️ Troubleshooting

### Dashboard Issues

**Problem**: Container won't start
```bash
# Check logs
docker logs ipsec-management

# Verify database
docker logs ipsec-postgres

# Check health
curl http://localhost:8443/health
```

**Problem**: Cannot access dashboard
- Check firewall: `sudo ufw status` (Linux) or Windows Firewall
- Verify port binding: `docker ps`
- Check service status: `docker-compose ps`

### Linux Agent Issues

**Problem**: "This application should be run with sudo"
```bash
sudo python3 agent_ui.py
```

**Problem**: StrongSwan not found
```bash
sudo apt install strongswan strongswan-pki
```

**Problem**: Cannot sync with server
- Check CENTRAL_SERVER_URL in `agent_ui.py`
- Test connectivity: `curl http://SERVER:8443/health`
- Verify firewall allows outbound connections

### Windows Agent Issues

**Problem**: "Run as Administrator required"
- Right-click PowerShell → Run as Administrator

**Problem**: IPsec policies not working
```powershell
# Start PolicyAgent service
Start-Service PolicyAgent

# Verify service
Get-Service PolicyAgent
```

**Problem**: Tunnel not establishing
```powershell
# Check IPsec logs
Get-EventLog -LogName Security -Newest 20 | Where-Object {$_.EventID -eq 4650}

# View active SAs
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA
```

### General Tunnel Issues

**Problem**: Tunnel shows "DISCONNECTED"
1. Verify network connectivity: `ping REMOTE_IP`
2. Check firewall rules (UDP 500, 4500, ESP)
3. Verify PSK matches on both sides
4. Check IPsec logs on both endpoints

**Problem**: Traffic not flowing through tunnel
1. Verify routing tables
2. Check traffic selectors match
3. Confirm subnet configurations
4. Use `tcpdump` or Wireshark to capture ESP packets

## 🧪 Testing

### Unit Tests
```bash
cd tests
pytest test_agents.py
pytest test_api.py
```

### Integration Tests
```bash
# Test dashboard health
curl http://localhost:8443/health

# Test device registration
curl -X POST http://localhost:8443/api/v1/devices \
  -H "Content-Type: application/json" \
  -d '{"id":"test-device","name":"test","os_type":"LINUX","ip_address":"192.168.1.100"}'

# Test tunnel creation
curl -X POST http://localhost:8443/api/v1/tunnels \
  -H "Content-Type: application/json" \
  -d '{"name":"test-tunnel","device_id":"test-device","local_address":"192.168.1.100","remote_gateway":"192.168.2.100","ipsec_mode":"esp-tunnel","encryption_algorithm":"aes256","integrity_algorithm":"sha256","psk":"TestKey123!"}'
```

### Network Tests
```bash
# Capture IPsec traffic
sudo tcpdump -i any -n esp

# Monitor tunnel status
watch -n 5 'sudo swanctl --list-sas'

# Test encrypted connectivity
ping -c 4 REMOTE_IP
traceroute REMOTE_IP
```

## 📦 Deployment Package

A ready-to-deploy package is available at `E:\navy\ipsec-dashboard-complete.zip` containing:
- `docker-compose-ready.yml` - Production container config
- `app.py` - Flask application
- `wsgi.py` - WSGI configuration
- `config.yaml` - Server settings
- `api/` - REST API modules
- `models/` - Database models
- `services/` - Business logic
- `database/` - Schema files
- `utils/` - Helper utilities

**Deploy in 3 steps**:
1. Extract to server: `unzip ipsec-dashboard-complete.zip -d /opt/ipsec-dashboard`
2. Start containers: `docker-compose -f docker-compose-ready.yml up -d`
3. Access dashboard: `http://SERVER-IP:8443`

## 📊 Performance Metrics

- **Dashboard Response Time**: < 100ms average
- **Tunnel Establishment**: 2-5 seconds (IKEv2)
- **Throughput**: Near line-rate (depends on hardware and encryption)
- **Concurrent Tunnels**: 100+ per agent (tested)
- **Concurrent Devices**: 1000+ per dashboard (PostgreSQL scalability)

## 🤝 Contributing

We welcome contributions! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

For bug reports, use GitHub Issues.

## 📄 License

MIT License - See [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **StrongSwan** - IPsec implementation for Linux
- **Windows IPsec Stack** - Native Windows IPsec
- **Flask** - Web framework for dashboard
- **PostgreSQL** - Database backend
- **Docker** - Containerization platform

## 📞 Support

- **Documentation**: See [USER_GUIDE.md](USER_GUIDE.md)
- **Quick Start**: See [QUICK_START_GUIDE.md](QUICK_START_GUIDE.md)
- **API Reference**: See [API_INTEGRATION_GUIDE.md](API_INTEGRATION_GUIDE.md)
- **Issues**: GitHub Issues tracker
- **Version**: 1.0.0
- **Last Updated**: January 2026

---

**Made with ❤️ for secure networking**
