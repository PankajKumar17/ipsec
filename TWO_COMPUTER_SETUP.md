# Setting Up IPsec Tunnel Between Two Computers

## Overview
This guide shows how to establish a real IPsec VPN tunnel between two computers using the Unified IPsec Solution.

## Architecture

```
Computer A (Windows)              Computer B (Windows/Linux/Mac)
192.168.1.100                     192.168.2.100
┌─────────────────┐              ┌─────────────────┐
│  IPsec Agent    │◄────────────►│  IPsec Agent    │
│  + WFP Manager  │   Encrypted  │  + strongSwan   │
└─────────────────┘   Tunnel     └─────────────────┘
        │                                  │
        │                                  │
        └──────────────┬───────────────────┘
                       │
                       ▼
            ┌──────────────────┐
            │ Central Server   │
            │ (Management)     │
            └──────────────────┘
```

## Prerequisites

### Both Computers Need:
1. ✅ Network connectivity (same LAN or routable IPs)
2. ✅ Firewall ports open:
   - **UDP 500** - IKE (Internet Key Exchange)
   - **UDP 4500** - NAT-T (NAT Traversal)
   - **IP Protocol 50** - ESP (Encapsulating Security Payload)
3. ✅ Agent installed and configured
4. ✅ Registered with central management server

## Step-by-Step Setup

### Step 1: Install Agent on Second Computer

#### On Computer B:

**Windows:**
```powershell
# Copy the agent directory
Copy-Item -Recurse E:\navy\navy\unified-ipsec-solution\agents\windows C:\IPsec-Agent

# Edit config
notepad C:\IPsec-Agent\config\config.yaml
```

**Linux:**
```bash
# Copy agent
sudo cp -r agents/linux /opt/ipsec-agent

# Edit config
sudo nano /opt/ipsec-agent/config/config.yaml
```

### Step 2: Configure Agent

Edit `config.yaml`:

```yaml
agent:
  log_level: INFO
  data_dir: ./data
  heartbeat_interval: 60
  sync_interval: 300  # 5 minutes

server:
  url: http://192.168.1.100:8443  # IP of computer running central server
  verify_ssl: false
  timeout: 30

```

### Step 3: Register Second Agent

**Windows (Computer B):**
```powershell
cd C:\IPsec-Agent
python src/main.py
```

**Linux (Computer B):**
```bash
cd /opt/ipsec-agent
sudo python3 src/main.py
```

Agent will auto-register with server!

### Step 4: Verify Both Devices Registered

```bash
# Check registered devices
curl http://localhost:8443/api/v1/devices

# Should show 2 devices
```

### Step 5: Open Firewall Ports

#### Windows (both computers):
```powershell
# Allow IPsec traffic
New-NetFirewallRule -DisplayName "IPsec IKE" -Direction Inbound -Protocol UDP -LocalPort 500 -Action Allow
New-NetFirewallRule -DisplayName "IPsec NAT-T" -Direction Inbound -Protocol UDP -LocalPort 4500 -Action Allow
New-NetFirewallRule -DisplayName "IPsec ESP" -Direction Inbound -Protocol 50 -Action Allow
```

#### Linux (Computer B):
```bash
# Using ufw
sudo ufw allow 500/udp
sudo ufw allow 4500/udp
sudo ufw allow esp

# Or using iptables
sudo iptables -A INPUT -p udp --dport 500 -j ACCEPT
sudo iptables -A INPUT -p udp --dport 4500 -j ACCEPT
sudo iptables -A INPUT -p esp -j ACCEPT
```

### Step 6: Create Bidirectional Tunnel

Run the automated setup script:

```bash
python setup_two_computer_tunnel.py
```

**Or manually create tunnels:**

```bash
python create_bidirectional_tunnel.py
```

The script will:
1. List all registered devices
2. Prompt for subnet configuration
3. Set pre-shared key
4. Create tunnel A→B
5. Create tunnel B→A

### Step 7: Verify Tunnel Establishment

#### Check Tunnel Status (API):
```bash
curl http://localhost:8443/api/v1/tunnels
```

#### Check in Web UI:
Open: http://localhost:8443/#tunnels

Look for status changing from "disconnected" → "established"

#### Check Agent Logs:

**Computer A:**
```powershell
# Look for:
# - "Synchronizing tunnels"
# - "Establishing new tunnel"
# - "Tunnel added successfully"
```

**Computer B:**
```bash
# Check syslog or agent output
tail -f /var/log/ipsec-agent.log
```

## Testing the Tunnel

### From Computer A:
```bash
# Ping through tunnel to Computer B's subnet
ping 192.168.2.100
```

### From Computer B:
```bash
# Ping through tunnel to Computer A's subnet
ping 192.168.1.100
```

### Check Traffic Stats:
```bash
curl http://localhost:8443/api/v1/tunnels/{tunnel-id}/status
```

Should show:
- `bytes_in` increasing
- `bytes_out` increasing
- `ike_state: "established"`
- `child_state: "established"`

## Troubleshooting

### Problem: Devices Not Registering

**Solution:**
```bash
# Check server is reachable from Computer B
curl http://<computer-a-ip>:8443/health

# Check agent logs for errors
# Verify server URL in config.yaml
```

### Problem: Tunnel Stays "Disconnected"

**Checklist:**
- [ ] Both agents running?
- [ ] Firewall ports open? (500, 4500, ESP)
- [ ] Same PSK on both sides?
- [ ] Correct IP addresses?
- [ ] Network connectivity? (`ping <remote-ip>`)
- [ ] Waited 5+ minutes for sync?

**Debug:**
```powershell
# Check Windows IPsec status
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA

# Check WFP filters
netsh wfp show filters
```

### Problem: "Access Denied" on Windows

**Solution:**
Run agent as Administrator:
```powershell
# Run PowerShell as Admin
Start-Process python -ArgumentList "src/main.py" -Verb RunAs
```

### Problem: PSK Mismatch

**Error:** Authentication failed

**Solution:**
Ensure **exact same PSK** on both tunnel configs:
```bash
# Check PSK in database
python -c "
from app import app
from models.tunnel import Tunnel
with app.app_context():
    for t in Tunnel.query.all():
        print(f'{t.name}: {t.config.get(\"psk\")}')"
```

## Configuration Examples

### Scenario 1: Home Office to Branch Office

**Computer A (Home):**
- IP: 192.168.1.100
- Subnet: 192.168.1.0/24

**Computer B (Branch):**
- IP: 10.20.30.40 (Public IP)
- Subnet: 10.0.0.0/24

**Tunnel Config:**
```json
{
  "device_a": {
    "local_address": "192.168.1.100",
    "local_subnet": "192.168.1.0/24",
    "remote_gateway": "10.20.30.40",
    "remote_subnet": "10.0.0.0/24"
  },
  "device_b": {
    "local_address": "10.20.30.40",
    "local_subnet": "10.0.0.0/24",
    "remote_gateway": "192.168.1.100",
    "remote_subnet": "192.168.1.0/24"
  },
  "psk": "SuperSecretKey123!"
}
```

### Scenario 2: Road Warrior (Laptop)

**Central Server:**
- IP: 203.0.113.10 (Public)
- Subnet: 10.10.0.0/16

**Laptop (Dynamic IP):**
- IP: Changes dynamically
- Use: `0.0.0.0` for local_address
- Gateway: 203.0.113.10

## Security Best Practices

### 1. Use Strong PSK
```bash
# Generate strong PSK
openssl rand -base64 32
# Example: Xk7mP9nQ2sT4vW8yA3bC5dE6fG7hI8jK0lM1nO2pQ3r=
```

### 2. Certificate Authentication (Recommended)
```bash
# Coming soon: Auto-cert generation
# Will eliminate PSK security concerns
```

### 3. Regular Key Rotation
```yaml
# In tunnel config
lifetime: 3600  # Rekey every hour
```

### 4. Restrict Subnets
```bash
# Only expose needed networks
local_subnet: "10.10.10.0/24"  # Specific subnet
# NOT: "0.0.0.0/0"  # Entire internet
```

## Monitoring

### Dashboard View
http://localhost:8443/

Shows:
- Total tunnels
- Active connections
- Aggregate bandwidth
- Device health

### Real-time Stats
```bash
# Watch tunnel stats update
watch -n 5 'curl -s http://localhost:8443/api/v1/tunnels | jq ".tunnels[] | {name, ike_state, bytes_in, bytes_out}"'
```

### Alert on Disconnection
```python
# Add to monitoring script
if tunnel['ike_state'] != 'established':
    send_alert(f"Tunnel {tunnel['name']} is down!")
```

## Advanced: Three+ Computers (Mesh)

For full mesh between 3 computers:

```
A ←→ B
A ←→ C
B ←→ C

= 6 tunnels total (bidirectional pairs)
```

Run script multiple times:
```bash
python setup_two_computer_tunnel.py
# Choose A and B

python setup_two_computer_tunnel.py
# Choose A and C

python setup_two_computer_tunnel.py
# Choose B and C
```

## Quick Reference

| Command | Purpose |
|---------|---------|
| `python setup_two_computer_tunnel.py` | Automated setup |
| `curl http://localhost:8443/api/v1/devices` | List devices |
| `curl http://localhost:8443/api/v1/tunnels` | List tunnels |
| `Get-NetIPsecMainModeSA` | Windows: Check IKE |
| `Get-NetIPsecQuickModeSA` | Windows: Check ESP |
| `ipsec status` | Linux: Check strongSwan |
| `netsh wfp show filters` | Windows: Check WFP |

## Success Checklist

- [x] Two computers on network
- [x] Both agents installed
- [x] Both registered with server
- [x] Firewall ports open (500, 4500, ESP)
- [x] Bidirectional tunnels created
- [x] Same PSK on both sides
- [x] Agents synced (5+ min wait)
- [x] Tunnel state: "established"
- [x] Traffic flowing (ping test)
- [x] Stats updating in UI

**Your tunnel should now be fully operational!** 🎉
