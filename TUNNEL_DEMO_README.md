# IPsec Tunnel Demo Setup - README

## Overview

This guide sets up a secure IPsec tunnel between two Windows devices on the same network (192.168.223.95 and 192.168.223.126). All traffic between these devices will be encrypted and can be monitored through the central management dashboard.

## What You've Got

✅ **Central Management Server** running on `192.168.223.95:8443`  
✅ **Two Devices Registered** in the database  
✅ **Tunnel Configuration Created**  
✅ **Setup Scripts Ready**

## Prerequisites

### Required Software

1. **strongSwan** - Open-source IPsec implementation
   - Windows: Download from https://www.strongswan.org/download.html
   - Install to default location: `C:\Program Files\strongSwan`
   - **Important:** Select "Install as Windows Service" during installation

2. **Python 3.x** (Already have it if you ran setup_tunnel_demo.py)
   - Required for test scripts

3. **Administrator Access** on both devices
   - Needed to configure firewall and IPsec service

### Network Requirements

- Both devices must be on the same network (192.168.223.x)
- No NAT between the devices (site-to-site tunnel)
- Firewall must allow:
  - UDP port 500 (IKE)
  - UDP port 4500 (NAT-Traversal)
  - ESP protocol (IP protocol 50)

## Quick Start (5 Minutes)

### Step 1: Run Quick Start Script

```powershell
.\QUICK_START.ps1
```

This displays a formatted guide with all necessary information.

### Step 2: Configure Device 1 (192.168.223.95)

**Open PowerShell as Administrator:**

```powershell
cd e:\navy\navy\unified-ipsec-solution
.\setup_tunnel.ps1 -Action setup -Role device1
```

This will:
1. ✅ Verify strongSwan installation
2. ✅ Configure Windows Firewall rules
3. ✅ Create IPsec configuration files
4. ✅ Start strongSwan service
5. ✅ Show tunnel status

### Step 3: Configure Device 2 (192.168.223.126)

**Copy the project folder to Device 2, then:**

```powershell
cd <path-to-unified-ipsec-solution>
.\setup_tunnel.ps1 -Action setup -Role device2
```

### Step 4: Verify Tunnel

**On either device:**

```powershell
.\setup_tunnel.ps1 -Action status
```

You should see:
```
Security Associations (1 up, 0 connecting):
Tunnel-Device-1-Gateway-to-Device-2-Client[1]: ESTABLISHED
```

### Step 5: Test Traffic

**On Device 2 (192.168.223.126) - Start Test Server:**

```bash
python test_tunnel_traffic.py
# Choose: 1 (Run as SERVER)
```

**On Device 1 (192.168.223.95) - Send Test Data:**

```bash
python test_tunnel_traffic.py
# Choose: 2 (Run as CLIENT)
```

You'll see:
- ICMP pings encrypted through tunnel
- TCP data transfer with acknowledgments
- UDP packet exchange
- Real-time traffic statistics

### Step 6: Monitor Dashboard

Open browser: **http://192.168.223.95:8443**

Navigate to **Tunnels** tab to see:
- Tunnel status (ESTABLISHED/DISCONNECTED)
- Real-time traffic statistics
- Bytes in/out, packets in/out
- Tunnel topology visualization

## Configuration Details

### Device 1 (Gateway) Configuration

**Location:** `C:\Program Files\strongSwan\etc\ipsec.conf`

```conf
conn Tunnel-Device-1-Gateway-to-Device-2-Client
    auto=start
    type=tunnel
    keyexchange=ikev2
    
    left=192.168.223.95
    leftsubnet=192.168.223.95/32
    leftid=device1
    leftauth=psk
    
    right=192.168.223.126
    rightsubnet=192.168.223.126/32
    rightid=device2
    rightauth=psk
    
    ike=aes256-sha256-modp2048!
    esp=aes256-sha256!
```

### Device 2 (Client) Configuration

**Location:** `C:\Program Files\strongSwan\etc\ipsec.conf`

Same as Device 1, but with `left` and `right` swapped.

### Pre-Shared Key

**Location:** `C:\Program Files\strongSwan\etc\ipsec.secrets`

```
device1 device2 : PSK "ChangeThisStrongPreSharedKey123!@#"
```

⚠️ **Security Note:** In production, change this to a strong random key!

## PowerShell Commands Reference

### Initial Setup
```powershell
.\setup_tunnel.ps1 -Action setup -Role device1    # For Device 1
.\setup_tunnel.ps1 -Action setup -Role device2    # For Device 2
```

### Service Management
```powershell
.\setup_tunnel.ps1 -Action start      # Start IPsec service
.\setup_tunnel.ps1 -Action stop       # Stop IPsec service
```

### Status & Testing
```powershell
.\setup_tunnel.ps1 -Action status     # Check tunnel status
.\setup_tunnel.ps1 -Action test       # Test connectivity with ping
.\setup_tunnel.ps1 -Action monitor    # Real-time monitoring (updates every 10s)
```

## Manual Commands (strongSwan CLI)

If you prefer manual control:

```cmd
cd "C:\Program Files\strongSwan\bin"

:: Check configuration
ipsec.exe checkconfig

:: Show all connections
ipsec.exe statusall

:: Start a specific tunnel
ipsec.exe up Tunnel-Device-1-Gateway-to-Device-2-Client

:: Stop a specific tunnel
ipsec.exe down Tunnel-Device-1-Gateway-to-Device-2-Client

:: Restart strongSwan
net stop "strongSwan IPsec Service"
net start "strongSwan IPsec Service"
```

## Verification Steps

### 1. Check Service Status

**Windows Services:**
- Press `Win + R`, type `services.msc`
- Find "strongSwan IPsec Service"
- Status should be "Running"

### 2. Check Tunnel Status

```powershell
.\setup_tunnel.ps1 -Action status
```

Look for:
```
ESTABLISHED ... 192.168.223.95[device1]...192.168.223.126[device2]
INSTALLED, TUNNEL, ESP SPIs: ...
```

### 3. Test Connectivity

```powershell
# Simple ping test
ping 192.168.223.126 -n 5

# Or use test script
.\setup_tunnel.ps1 -Action test
```

### 4. Capture Encrypted Traffic

To verify traffic is encrypted:

**Install Wireshark (optional):**
```powershell
# Capture ESP packets
"C:\Program Files\Wireshark\tshark.exe" -i Ethernet -f "esp"
```

You should see ESP packets instead of plain ICMP/TCP/UDP!

### 5. Check Dashboard

1. Open http://192.168.223.95:8443
2. Go to "Tunnels" tab
3. Look for "Tunnel-Device-1-Gateway-to-Device-2-Client"
4. Status should show "ESTABLISHED"
5. Traffic counters should increase as you send data

## Troubleshooting

### Tunnel Not Establishing

**Symptoms:**
- `ipsec statusall` shows no connections
- Service starts but tunnel doesn't establish

**Solutions:**

1. **Check firewall rules:**
   ```powershell
   Get-NetFirewallRule | Where-Object {$_.DisplayName -like "*IPsec*"}
   ```
   Should show 3 rules: IKE (500), NAT-T (4500), ESP (50)

2. **Verify PSK matches on both devices:**
   - Check `C:\Program Files\strongSwan\etc\ipsec.secrets`
   - Must be EXACTLY the same on both sides

3. **Check network connectivity:**
   ```powershell
   Test-Connection 192.168.223.126 -Count 5
   ```

4. **Review logs:**
   - Location: `C:\Program Files\strongSwan\var\log\charon.log`
   - Look for errors like:
     - "no proposal found" → Algorithm mismatch
     - "authentication failed" → PSK mismatch
     - "cannot reach peer" → Network/firewall issue

### Traffic Not Encrypted

**Symptoms:**
- Tunnel shows ESTABLISHED
- But traffic goes unencrypted

**Solutions:**

1. **Verify traffic selectors:**
   ```powershell
   ipsec.exe statusall
   ```
   Look for: `192.168.223.95/32 === 192.168.223.126/32`

2. **Check routing:**
   ```powershell
   route print
   ```

3. **Test with tcpdump/Wireshark:**
   - Should see ESP packets, NOT plain ICMP packets

### Dashboard Not Showing Tunnel

**Symptoms:**
- Tunnel works but doesn't appear in dashboard

**Solutions:**

1. **Check database registration:**
   ```bash
   curl http://192.168.223.95:8443/api/v1/tunnels
   ```

2. **Refresh browser** (Ctrl + F5)

3. **Check central server logs:**
   - Look at the terminal where app.py is running

### Performance Issues

**Symptoms:**
- High latency
- Low throughput

**Solutions:**

1. **Reduce logging verbosity:**
   - Edit ipsec.conf: `charondebug="ike 1, knl 1"`

2. **Use hardware AES acceleration:**
   - Modern CPUs support AES-NI
   - Automatically used if available

3. **Change encryption algorithm:**
   - Edit ipsec.conf: `esp=aes128-sha256!` (faster than AES-256)

## Advanced Usage

### Enable Certificate-Based Authentication

Instead of PSK, you can use certificates:

1. Generate CA and certificates (see TUNNEL_SETUP_GUIDE.md)
2. Update ipsec.conf:
   ```conf
   leftauth=pubkey
   rightauth=pubkey
   leftcert=device1Cert.pem
   ```
3. Update ipsec.secrets:
   ```
   : RSA device1Key.pem
   ```

### Add More Traffic Selectors

To tunnel entire subnets:

```conf
leftsubnet=10.0.1.0/24
rightsubnet=10.0.2.0/24
```

### Configure Multiple Tunnels

Add more `conn` sections to ipsec.conf with different names.

## API Reference

### Get All Tunnels
```bash
curl http://192.168.223.95:8443/api/v1/tunnels
```

### Get Specific Tunnel Status
```bash
curl http://192.168.223.95:8443/api/v1/tunnels/<tunnel-id>/status
```

### Update Tunnel Statistics (Agent API)
```bash
curl -X POST http://192.168.223.95:8443/api/v1/tunnels/<tunnel-id>/stats \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-api-key>" \
  -d '{"ike_state": "ESTABLISHED", "bytes_in": 1024, "bytes_out": 2048}'
```

## Files Created

- `setup_tunnel_demo.py` - Python script to register devices and create tunnel
- `setup_tunnel.ps1` - PowerShell automation for Windows configuration
- `test_tunnel_traffic.py` - Traffic generation and monitoring script
- `QUICK_START.ps1` - Interactive quick start guide
- `TUNNEL_SETUP_GUIDE.md` - Comprehensive setup documentation
- `TUNNEL_DEMO_README.md` - This file

## Security Considerations

### For Demo/Testing (Current Setup)
- ✅ Pre-shared key authentication
- ✅ AES-256 encryption
- ✅ SHA-256 integrity
- ✅ Perfect Forward Secrecy (DH Group 14)

### For Production
- 🔒 Change PSK to strong random value (30+ characters)
- 🔒 Use certificate-based authentication
- 🔒 Enable strict logging and monitoring
- 🔒 Implement key rotation policies
- 🔒 Add intrusion detection/prevention
- 🔒 Regular security audits

## Next Steps

1. ✅ **Test Basic Connectivity**
   - Ping between devices
   - Verify encryption with packet capture

2. ✅ **Send Application Traffic**
   - HTTP requests
   - File transfers
   - Database connections

3. ✅ **Monitor Dashboard**
   - Watch real-time statistics
   - Analyze traffic patterns

4. 🎯 **Implement Agents**
   - Auto-report statistics to central server
   - Auto-configure tunnels from central management
   - Health monitoring and auto-recovery

5. 🎯 **Scale Up**
   - Add more devices
   - Create mesh topology
   - Implement policy-based routing

## Support & Documentation

- 📖 Full Guide: `TUNNEL_SETUP_GUIDE.md`
- 🔧 strongSwan Docs: https://docs.strongswan.org/
- 💬 IPsec Basics: RFC 4301, RFC 7296
- 🐛 Logs: `C:\Program Files\strongSwan\var\log\charon.log`

## Success Criteria

You've successfully set up the tunnel when:
- ✅ `ipsec statusall` shows ESTABLISHED
- ✅ Ping works: `ping 192.168.223.126`
- ✅ Wireshark shows ESP packets
- ✅ Dashboard displays tunnel with traffic stats
- ✅ Test script shows successful data exchange

---

**Happy Tunneling! 🚀**

For questions or issues, check the logs first, then refer to TUNNEL_SETUP_GUIDE.md for detailed troubleshooting steps.
