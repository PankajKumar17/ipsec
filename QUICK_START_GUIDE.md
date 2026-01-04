# Quick Start Guide - Unified IPsec Solution

Get your IPsec network up and running in 5 minutes! This guide shows you how to set up the central dashboard on one machine and connect Windows/Linux agents from other machines on the same WiFi.

## Prerequisites

- **Dashboard Machine**: Any computer with Python 3.8+ and PostgreSQL
- **Agent Machines**: Windows 10/11 or Linux (Ubuntu/Debian/RHEL)
- **Network**: All machines on the same WiFi/LAN
- **Ports**: Ensure port 8443 is accessible between machines

---

## Step 1: Set Up Central Dashboard (Server Machine)

### Option A: Using Docker (Recommended)

```bash
# Navigate to central management directory
cd central-management

# Copy environment template
cp .env.example .env

# Edit passwords (optional but recommended)
nano .env

# Start all services
docker-compose up -d

# Check if running
docker-compose ps
docker-compose logs -f management-server
```

Dashboard will be available at `http://localhost:8443`

### Option B: Manual Installation

```bash
# Navigate to central management directory
cd central-management

# Install dependencies
pip install -r requirements.txt

# Set up database (PostgreSQL must be running)
# Edit config.yaml with your database credentials

# Initialize database
python -c "from app import app; from database import init_db; app.app_context().push(); init_db()"

# Create admin user
python -c "
from app import app
from database import db
from models.user import User

with app.app_context():
    admin = User(username='admin', email='admin@example.com', role='admin')
    admin.set_password('admin123')
    db.session.add(admin)
    db.session.commit()
    print('✓ Admin user created: admin/admin123')
"

# Start server
python app.py
```

Server will start at `http://0.0.0.0:8443`

---

## Step 2: Access Dashboard

1. **Open browser**: Navigate to `http://[SERVER-IP]:8443`
   - Example: `http://192.168.1.100:8443`
   - Or on same machine: `http://localhost:8443`

2. **Login**:
   - Username: `admin`
   - Password: `admin123`

3. **Find your server IP** (needed for agents):
   ```bash
   # Windows
   ipconfig | findstr "IPv4"
   
   # Linux
   ip addr show | grep "inet "
   ```
   - Example: `192.168.1.100`

---

## Step 3: Connect Windows Agent

### On Windows Machine (10/11)

1. **Open PowerShell as Administrator** (Right-click → Run as Administrator)

2. **Navigate to agent directory**:
   ```powershell
   cd E:\navy\navy\unified-ipsec-solution\agents\windows\src
   ```

3. **Run Windows Agent UI**:
   ```powershell
   .\agent_ui.ps1
   ```

4. **Agent UI will open** - You'll see 5 tabs:
   - Dashboard
   - Policies
   - Tunnels
   - Certificates
   - Custom Tunnels ← **Use this for quick setup**

### Configure Connection to Dashboard

**Method 1: Using Dashboard Tab (For Managed Devices)**

1. Click **"Dashboard"** tab
2. Enter server URL: `http://192.168.1.100:8443` (use your server IP)
3. Click **"Connect"**
4. Login with credentials
5. Device will appear in dashboard automatically

**Method 2: Using Custom Tunnels (For Direct Tunnels)**

1. Click **"Custom Tunnels"** tab
2. Fill in details:
   - **Name**: `my-tunnel`
   - **Peer Address**: `192.168.1.100` (dashboard server IP)
   - **Peer Port**: `5500`
   - **Local Virtual IP**: `10.255.0.5`
   - **Peer Virtual IP**: `10.255.0.6`
   - ✓ Check **"Route all internet traffic through tunnel"** (if desired)
3. Click **"Start Tunnel"**
4. Tunnel will connect and appear in dashboard!

### Verify Windows Connection

```powershell
# Check tunnel status in PowerShell
Get-NetRoute -DestinationPrefix 0.0.0.0/0

# Test connectivity
ping 10.255.0.6

# Check tunnel stats in Agent UI
# Look at Custom Tunnels tab → Status column
```

---

## Step 4: Connect Linux Agent

### On Linux Machine (Ubuntu/Debian/RHEL)

1. **Open Terminal**

2. **Navigate to agent directory**:
   ```bash
   cd /path/to/unified-ipsec-solution/agents/linux/src
   ```

3. **Install dependencies** (first time only):
   ```bash
   sudo apt-get update
   sudo apt-get install -y python3 python3-pip strongswan strongswan-pki libcharon-extra-plugins
   pip3 install -r requirements.txt
   ```

4. **Run Linux Agent**:
   ```bash
   # For GUI (if available)
   python3 agent_ui.py
   
   # For command-line
   sudo python3 main.py
   ```

### Configure Linux Agent

**Edit Configuration File**:
```bash
# Open config file
nano ../config/config.yaml

# Set server URL
server:
  url: "http://192.168.1.100:8443"  # Your dashboard IP
  api_key: ""  # Will be auto-generated on first connect
```

**Start Agent**:
```bash
# Run as service (recommended)
sudo systemctl start ipsec-agent
sudo systemctl status ipsec-agent

# Or run manually
sudo python3 main.py
```

### Verify Linux Connection

```bash
# Check StrongSwan status
sudo ipsec status

# Check active tunnels
sudo ipsec statusall

# View agent logs
sudo journalctl -u ipsec-agent -f

# Test connectivity
ping 10.255.0.6
```

---

## Step 5: Create Tunnel from Dashboard

Now that agents are connected, create a tunnel between them:

1. **Go to Dashboard** → **Tunnels** tab
2. Click **"Create New Tunnel"**
3. Fill in details:
   - **Name**: `Windows-to-Server`
   - **Source Device**: Select your Windows machine
   - **Destination Device**: Select your Linux machine
   - **Local Subnet**: `10.0.0.0/24`
   - **Remote Subnet**: `10.0.1.0/24`
   - **IPsec Mode**: `ESP Tunnel`
   - **Encryption**: `AES-256-GCM`
   - **PSK**: Enter a strong password
4. Click **"Create Tunnel"**

### Verify Tunnel

```bash
# On Windows (PowerShell)
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA

# On Linux
sudo ipsec statusall
sudo ip xfrm state
```

You should see:
- ✅ Tunnel status: **ESTABLISHED**
- ✅ Bytes In/Out increasing
- ✅ Green indicator in dashboard

---

## Step 6: Test Connectivity

### From Windows to Linux

```powershell
# Ping Linux machine through tunnel
ping 10.0.1.100

# Traceroute to see encrypted path
tracert 10.0.1.100
```

### From Linux to Windows

```bash
# Ping Windows machine through tunnel
ping 10.0.0.100

# Traceroute
traceroute 10.0.0.100

# Monitor tunnel traffic
sudo tcpdump -i any esp
```

### Check Dashboard

1. Go to **Dashboard** → **Monitoring**
2. You should see:
   - Active tunnels: **1**
   - Bytes transferred: **Increasing**
   - Latency graph: **Real-time data**

---

## Common Scenarios

### Scenario 1: Direct Windows-to-Windows Tunnel (No Dashboard)

**Machine 1 (Peer Endpoint)**:
```powershell
cd agents\windows\src
python peer_endpoint.py 5500
```

**Machine 2 (Client)**:
```powershell
cd agents\windows\src
.\agent_ui.ps1

# In Custom Tunnels tab:
# - Peer Address: [Machine 1 IP]
# - Peer Port: 5500
# - Click "Start Tunnel"
```

### Scenario 2: Linux-to-Linux Tunnel

**Both Machines**:
```bash
# Machine 1 (Server)
python3 peer_endpoint.py 5500

# Machine 2 (Client)
sudo python3 main.py --peer [Machine1-IP]:5500
```

### Scenario 3: Site-to-Site VPN

1. **Set up dashboard** on central server
2. **Install agents** on gateway machines at each site
3. **Configure tunnels** with full subnet routing
4. **Enable IP forwarding** on gateways:
   ```bash
   # Linux
   sudo sysctl -w net.ipv4.ip_forward=1
   
   # Windows
   Set-NetIPInterface -Forwarding Enabled
   ```

---

## Troubleshooting

### Dashboard Not Accessible

```bash
# Check if service is running
docker-compose ps  # If using Docker

# Check firewall
sudo ufw allow 8443  # Linux
netsh advfirewall firewall add rule name="IPsec Dashboard" dir=in action=allow protocol=TCP localport=8443  # Windows

# Check logs
docker-compose logs management-server
# or
tail -f /var/log/ipsec-server/app.log
```

### Windows Agent Not Starting

```powershell
# Run as Administrator
# Check PowerShell execution policy
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Check if Python is in PATH
python --version

# Install required packages
pip install -r requirements.txt
```

### Linux Agent Connection Failed

```bash
# Check StrongSwan status
sudo systemctl status strongswan

# Restart StrongSwan
sudo systemctl restart strongswan

# Check connectivity to dashboard
curl http://192.168.1.100:8443/health

# View detailed logs
sudo tail -f /var/log/syslog | grep charon
```

### Tunnel Not Establishing

1. **Check IPs and ports** are correct
2. **Verify firewall** allows UDP 500, 4500 and ESP (protocol 50)
3. **Check PSK** matches on both sides
4. **Review logs**:
   ```bash
   # Windows
   Get-EventLog -LogName Application -Source "IPsec"
   
   # Linux
   sudo journalctl -u strongswan -f
   ```

### Custom Tunnel Not Working

```powershell
# Check adapter status
Get-NetAdapter | Where-Object {$_.Name -like "*UnifiedIPsec*"}

# Check routes
Get-NetRoute | Where-Object {$_.NextHop -eq "10.255.0.6"}

# View tunnel logs
Get-Content agents\windows\src\tunnel_*.log -Tail 50
```

---

## Quick Reference

### Dashboard URLs

- **Web UI**: `http://[SERVER-IP]:8443`
- **API**: `http://[SERVER-IP]:8443/api/v1`
- **Health Check**: `http://[SERVER-IP]:8443/health`
- **Metrics**: `http://[SERVER-IP]:9090/metrics`

### Default Credentials

- **Username**: `admin`
- **Password**: `admin123`
- ⚠️ **Change this immediately in production!**

### Important Ports

| Port | Protocol | Purpose |
|------|----------|---------|
| 8443 | TCP | Dashboard Web UI & API |
| 9090 | TCP | Prometheus Metrics |
| 500 | UDP | IKE (Key Exchange) |
| 4500 | UDP | NAT-T (NAT Traversal) |
| 5500 | UDP | Custom Tunnel Protocol |
| 50 | ESP | Encrypted Traffic |

### File Locations

**Windows Agent**:
- UI: `agents\windows\src\agent_ui.ps1`
- Config: `agents\windows\config\config.yaml`
- Logs: `agents\windows\src\tunnel_*.log`

**Linux Agent**:
- Main: `agents/linux/src/main.py`
- Config: `agents/linux/config/config.yaml`
- Logs: `/var/log/ipsec-agent/`

**Dashboard**:
- App: `central-management/app.py`
- Config: `central-management/config.yaml`
- Logs: `/var/log/ipsec-server/app.log`

---

## Next Steps

Once your basic setup is working:

1. **Secure the Installation**:
   - Change default passwords
   - Enable HTTPS/TLS
   - Configure firewall rules
   - Set up user accounts with limited permissions

2. **Configure Monitoring**:
   - Set up Grafana dashboards
   - Configure email alerts
   - Enable log aggregation

3. **Add More Devices**:
   - Deploy agents to additional machines
   - Create mesh topology
   - Configure policy-based routing

4. **Optimize Performance**:
   - Tune encryption algorithms
   - Adjust keepalive timers
   - Enable hardware acceleration

5. **Read Full Documentation**:
   - `README.md` - Complete overview
   - `API_INTEGRATION_GUIDE.md` - API reference
   - `DOCKER.md` - Container deployment
   - Platform-specific guides in each agent folder

---

## Support

- **Issues**: Check logs in dashboard and agent machines
- **Documentation**: See `README.md` files in each directory
- **Testing**: Run test scripts in `tests/` directory
- **Examples**: See setup scripts in root directory

**You're now running a secure IPsec VPN! 🎉**
