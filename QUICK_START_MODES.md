# 🚀 Quick Start: Testing All IPsec Modes

This guide will help you quickly test all 6 IPsec modes on your system.

## Prerequisites

- Windows 10/11 (for Windows testing)
- Administrator/sudo privileges
- Python 3.9+
- Network connectivity between test devices

---

## Windows Testing (5 minutes)

### Step 1: Run the Test Script

Open **PowerShell as Administrator**:

```powershell
cd e:\navy\navy\unified-ipsec-solution
python test_all_ipsec_modes.py
```

### Step 2: Expected Output

You should see:
```
✓ PASS - esp-tunnel
✓ PASS - esp-transport
✓ PASS - ah-tunnel
✓ PASS - ah-transport
✓ PASS - esp-ah-tunnel
✓ PASS - esp-ah-transport

Total: 6 | Passed: 6 | Failed: 0
```

### Step 3: Verify Rules Created

```powershell
# List all connection security rules
netsh advfirewall consec show rule name=all

# You should see 6 rules created:
# - UnifiedIPsec_Test_esp_tunnel
# - UnifiedIPsec_Test_esp_transport
# - UnifiedIPsec_Test_ah_tunnel
# - UnifiedIPsec_Test_ah_transport
# - UnifiedIPsec_Test_esp_ah_tunnel
# - UnifiedIPsec_Test_esp_ah_transport
```

### Step 4: Test Specific Mode

To test a specific mode with a peer:

```powershell
# Edit test_all_ipsec_modes.py and set:
# local_ip = "YOUR_LOCAL_IP"
# remote_ip = "YOUR_PEER_IP"

python test_all_ipsec_modes.py
```

### Step 5: Trigger Negotiation

```powershell
# Ping remote peer to trigger IPsec negotiation
ping REMOTE_IP

# View established Security Associations
netsh advfirewall monitor show qmsa all
```

---

## Linux Testing (StrongSwan)

### Step 1: Generate Configuration

```bash
cd agents/linux/src
python3 strongswan_config_generator.py
```

### Step 2: Install StrongSwan (if not installed)

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install strongswan strongswan-swanctl
```

**RHEL/CentOS:**
```bash
sudo yum install strongswan
```

### Step 3: Apply Configuration

```bash
# Copy generated config
sudo cp swanctl.conf /etc/swanctl/swanctl.conf

# Load configuration
sudo swanctl --load-all

# Start StrongSwan
sudo systemctl start strongswan
```

### Step 4: Verify

```bash
# Check status
sudo ipsec statusall

# View connections
sudo swanctl --list-conns
```

---

## macOS Testing

### Step 1: Run Test Script

```bash
cd agents/macos/src
sudo python3 ipsec_manager_modes.py
```

### Step 2: Verify Policies

```bash
# View Security Association Database
sudo setkey -D

# View Security Policy Database
sudo setkey -DP
```

---

## Central Management Dashboard Testing

### Step 1: Start the Server

```bash
cd central-management
python app.py
```

### Step 2: Run Database Migration

```bash
cd ..
python migrate_ipsec_modes.py
```

### Step 3: Access Dashboard

Open browser: `http://localhost:8443/create-tunnel`

### Step 4: Create Tunnel with Mode Selection

1. Fill in tunnel details:
   - Name: `Test-ESP-Tunnel`
   - Device ID: (your device ID)
   - Local IP: `10.221.108.81`
   - Remote IP: `10.221.108.85`

2. Select IPsec Mode:
   - Click on **ESP Tunnel Mode** card

3. Configure Crypto:
   - Encryption: `AES-256-CBC`
   - Integrity: `SHA-256`
   - DH Group: `Group 14 (2048-bit)`

4. Click **Create Tunnel**

### Step 5: Verify via API

```bash
curl http://localhost:8443/api/v1/tunnels
```

---

## Quick Test Scenarios

### Scenario 1: ESP Tunnel (Most Common)

**Windows:**
```powershell
$manager = New-Object WFPIPsecManager
$manager.create_ipsec_connection_security_rule(
    "Test-ESP",
    "10.221.108.81",
    "10.221.108.85",
    "test-psk",
    [IPsecMode]::ESP_TUNNEL
)
```

**Expected:** Encrypted tunnel between endpoints

### Scenario 2: ESP Transport (Host-to-Host)

**Use:** Direct communication between two hosts  
**Mode:** ESP Transport  
**Benefit:** Lower overhead than tunnel mode

### Scenario 3: AH Tunnel (Authentication Only)

**Use:** Where encryption is prohibited  
**Mode:** AH Tunnel  
**Note:** Provides authentication, no encryption

### Scenario 4: ESP+AH Combined (Maximum Security)

**Use:** High-security environments  
**Mode:** ESP+AH Tunnel  
**Benefit:** Both encryption and authentication

---

## Verification Commands Reference

### Windows
```powershell
# Connection security rules
netsh advfirewall consec show rule name=all

# Main Mode SAs (IKE)
netsh advfirewall monitor show mmsa all

# Quick Mode SAs (ESP/AH)
netsh advfirewall monitor show qmsa all

# PowerShell alternative
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA
```

### Linux
```bash
# StrongSwan status
sudo ipsec statusall

# List connections
sudo swanctl --list-conns

# List SAs
sudo swanctl --list-sas

# Logs
sudo journalctl -u strongswan -f
```

### macOS
```bash
# SAD (Security Association Database)
sudo setkey -D

# SPD (Security Policy Database)
sudo setkey -DP

# Racoon (IKE daemon) status
sudo launchctl list | grep racoon
```

---

## Troubleshooting Quick Fixes

### Windows: Rules not appearing
```powershell
# Restart Windows Firewall service
Restart-Service mpssvc

# Check Windows Firewall is running
Get-Service mpssvc
```

### Linux: StrongSwan not starting
```bash
# Check logs
sudo journalctl -xe

# Verify configuration syntax
sudo swanctl --load-all

# Restart service
sudo systemctl restart strongswan
```

### macOS: Policies not working
```bash
# Flush and reload
sudo setkey -F
sudo setkey -FP
sudo setkey -f /path/to/config

# Check racoon
sudo launchctl load -w /System/Library/LaunchDaemons/com.apple.racoon.plist
```

---

## Performance Testing

### Test Latency
```powershell
# Windows
ping -n 100 REMOTE_IP | findstr Average

# Linux/macOS
ping -c 100 REMOTE_IP | grep avg
```

### Test Throughput
```bash
# Install iperf3
# Server side
iperf3 -s

# Client side
iperf3 -c REMOTE_IP -t 30
```

### Compare Modes
1. Test without IPsec (baseline)
2. Test with ESP Tunnel
3. Test with ESP Transport
4. Test with ESP+AH Tunnel
5. Compare results

---

## Clean Up

### Windows
```powershell
# Remove all test rules
netsh advfirewall consec delete rule name=all
```

### Linux
```bash
# Stop StrongSwan
sudo systemctl stop strongswan

# Remove connections
sudo swanctl --unload-all
```

### macOS
```bash
# Flush policies
sudo setkey -F
sudo setkey -FP
```

---

## Next Steps

1. ✅ **Tested all 6 modes** - You've verified implementation
2. 🔄 **Cross-platform testing** - Test Windows ↔ Linux ↔ macOS
3. 📊 **Performance benchmarks** - Measure latency and throughput
4. 🔍 **Wireshark captures** - Verify encryption in packets
5. 🚀 **Production deployment** - Deploy to real devices

---

## Success Criteria

- [ ] All 6 modes create rules successfully on Windows
- [ ] StrongSwan config generates for all modes on Linux
- [ ] macOS setkey policies created for all modes
- [ ] Dashboard shows all 6 mode options
- [ ] API accepts all mode values
- [ ] Database stores mode configuration
- [ ] Cross-platform tunnel establishes (at least one mode)

---

## Support

If you encounter issues:

1. Check logs (see Verification Commands above)
2. Verify network connectivity (`ping`)
3. Check firewall rules allow IPsec (UDP 500, 4500, ESP protocol 50, AH protocol 51)
4. Ensure matching configurations on both peers
5. Review [IPSEC_MODES_IMPLEMENTATION.md](IPSEC_MODES_IMPLEMENTATION.md) for details

---

**Quick Start Complete!** 🎉

You now have all IPsec modes implemented and tested. Proceed to cross-platform testing and Wireshark validation.
