# Windows IPsec Setup - Quick Reference

## ✅ Current Status (January 2, 2026)

**Windows Side (10.221.108.81) - COMPLETED**
- ✅ Connection Security Rule created: `UnifiedIPsec_Test`
- ✅ Mode: ESP Tunnel
- ✅ Encryption: AES-256 with SHA-256
- ✅ PSK: `unified-ipsec-psk-2025-secure`
- ✅ Status: Active on all profiles

**Linux Side (10.221.108.85) - PENDING**
- ⏳ strongSwan needs to be configured
- ⏳ IPsec tunnel not yet established

---

## 🚀 Quick Start

### On Windows (10.221.108.81)

**Rule is already created!** To verify:
```powershell
# Run in Administrator PowerShell
netsh advfirewall consec show rule name=all
netsh advfirewall monitor show mmsa all
netsh advfirewall monitor show qmsa all
```

Or run the verification script:
```powershell
.\verify_windows_ipsec.ps1
```

### On Linux (10.221.108.85)

Transfer `linux_strongswan_setup.sh` to the Linux machine, then:

```bash
# Copy the file to Linux (from Windows)
scp linux_strongswan_setup.sh user@10.221.108.85:/tmp/

# SSH to Linux
ssh user@10.221.108.85

# Run the setup script as root
sudo bash /tmp/linux_strongswan_setup.sh
```

---

## 📋 Manual Linux Configuration

If you prefer manual setup instead of the script:

### 1. Install strongSwan
```bash
sudo apt-get update
sudo apt-get install strongswan strongswan-pki libcharon-extra-plugins
```

### 2. Configure /etc/ipsec.conf
```bash
sudo nano /etc/ipsec.conf
```

Add:
```
config setup
    charondebug="ike 2, knl 2, cfg 2"
    uniqueids=yes

conn windows-to-linux
    type=tunnel
    left=10.221.108.85
    leftsubnet=10.221.108.85/32
    right=10.221.108.81
    rightsubnet=10.221.108.81/32
    keyexchange=ikev2
    ike=aes256-sha256-modp2048!
    esp=aes256-sha256!
    authby=secret
    auto=start
    dpdaction=restart
    dpddelay=30s
```

### 3. Configure /etc/ipsec.secrets
```bash
sudo nano /etc/ipsec.secrets
```

Add:
```
10.221.108.85 10.221.108.81 : PSK "unified-ipsec-psk-2025-secure"
```

### 4. Start strongSwan
```bash
sudo chmod 600 /etc/ipsec.secrets
sudo ipsec restart
sudo ipsec status
```

---

## 🔍 Verification Steps

### Step 1: Check Linux IPsec Status
```bash
sudo ipsec statusall
sudo ipsec statusall | grep ESTABLISHED
```

Look for:
```
windows-to-linux[1]: ESTABLISHED 5 seconds ago
```

### Step 2: Test Connectivity
```bash
# From Linux
ping 10.221.108.81

# From Windows (PowerShell)
ping 10.221.108.85
```

### Step 3: Verify Windows SAs
```powershell
# Main Mode (IKE Phase 1)
netsh advfirewall monitor show mmsa all

# Quick Mode (ESP Phase 2)
netsh advfirewall monitor show qmsa all
```

Look for:
```
Main Mode SA:
  Local Address: 10.221.108.81
  Remote Address: 10.221.108.85
  Authentication: PSK
  Encryption: AES-256
  Integrity: SHA-256

Quick Mode SA:
  Source: 10.221.108.81
  Destination: 10.221.108.85
  Protocol: ESP
  Encryption: AES-256
  Integrity: SHA-256
```

### Step 4: Wireshark Packet Capture

**On Windows:**
```
1. Open Wireshark
2. Capture on network interface (Wi-Fi or Ethernet)
3. Filter: esp or isakmp or udp.port==500
4. Ping: ping 10.221.108.85
5. Look for:
   - ISAKMP packets (UDP 500) - IKE negotiation
   - ESP packets (Protocol 50) - Encrypted data
```

**What you should see:**
- Initial: ISAKMP Identity Protection (Main Mode negotiation)
- Then: ISAKMP Quick Mode (ESP SA establishment)
- Finally: ESP packets (encrypted ping traffic)

---

## 🐛 Troubleshooting

### No SAs Established

**Check Linux logs:**
```bash
sudo tail -f /var/log/syslog | grep charon
```

**Common issues:**
1. **Firewall blocking UDP 500/4500**
   ```bash
   sudo ufw allow 500/udp
   sudo ufw allow 4500/udp
   ```

2. **Wrong PSK**
   - Verify PSK matches on both sides
   - Check `/etc/ipsec.secrets` on Linux

3. **Crypto mismatch**
   - Windows uses: `ESP:SHA256-AES256`
   - Linux uses: `esp=aes256-sha256!`
   - These match (AES-256-CBC + HMAC-SHA-256)

### Ping Works But No Encryption

Check if SAs are actually established:
```bash
# Linux
sudo ipsec statusall | grep ESP

# Windows
netsh advfirewall monitor show qmsa all
```

If SAs not present, traffic is **NOT encrypted**.

### Windows Shows "No SAs Match"

This means:
- IPsec rule exists but not triggered
- No traffic has flowed yet OR
- Linux peer not responding to IKE

**Solution:** Generate traffic with ping

---

## 📊 Performance Testing

Once tunnel is established:

### Latency Test
```powershell
# Without IPsec (baseline)
ping 10.221.108.85 -n 100

# With IPsec (after establishment)
ping 10.221.108.85 -n 100
```

Expected overhead: **+1-2ms**

### Bandwidth Test
```bash
# Install iperf3 on both sides
sudo apt-get install iperf3  # Linux
# Windows: download from iperf.fr

# Linux as server
iperf3 -s

# Windows as client
iperf3 -c 10.221.108.85 -t 30
```

Expected throughput reduction: **10-20%** (AES-256 encryption overhead)

---

## 🔐 Security Validation

### 1. Verify Encryption Algorithm
```bash
# Linux
sudo ipsec statusall | grep ESP
# Should show: aes256-sha256

# Windows
netsh advfirewall monitor show qmsa all
# Should show: AES256, SHA256
```

### 2. Capture and Analyze
```
1. Start Wireshark capture
2. Ping between endpoints
3. Right-click ESP packet → Decode As → ESP
4. Verify payload is encrypted (no readable data)
```

### 3. Test Tunnel Failover
```bash
# Stop strongSwan
sudo ipsec stop

# Ping should fail
ping 10.221.108.81

# Restart strongSwan
sudo ipsec start

# Ping should succeed and re-establish tunnel
```

---

## 📁 File Locations

**Windows:**
- Rule Configuration: Registry (managed by netsh)
- Verification Script: `verify_windows_ipsec.ps1`
- Logs: Event Viewer → Windows Logs → Security

**Linux:**
- IPsec Config: `/etc/ipsec.conf`
- PSK Config: `/etc/ipsec.secrets`
- Logs: `/var/log/syslog` (grep charon)
- Status: `sudo ipsec statusall`

---

## 🎯 Next Steps for Hackathon

### Week 1 - Day 3 (Today)
- ✅ Windows IPsec rule created
- ⏳ Configure Linux strongSwan
- ⏳ Test connectivity and verify SAs
- ⏳ Wireshark capture showing ESP

### Week 1 - Days 4-5
- Add more peers (MacOS .173, Windows .1)
- Multi-tunnel testing (mesh topology)
- Performance benchmarking
- Document results

### Week 1 - Days 6-7
- Certificate-based authentication (replace PSK)
- ESP transport mode (in addition to tunnel)
- AH mode implementation
- Final testing and validation

### Week 2
- Documentation for submission
- Demo video creation
- Presentation slides
- Test validation report

---

## 🔄 Clean Up (If Needed)

**Remove Windows Rule:**
```powershell
netsh advfirewall consec delete rule name="UnifiedIPsec_Test"
```

**Stop Linux strongSwan:**
```bash
sudo ipsec stop
sudo ipsec down windows-to-linux
```

---

## 📞 Support Commands

**Windows:**
```powershell
# View all rules
netsh advfirewall consec show rule name=all

# Export configuration
netsh advfirewall export "C:\ipsec_backup.wfw"

# Import configuration
netsh advfirewall import "C:\ipsec_backup.wfw"
```

**Linux:**
```bash
# Detailed status
sudo ipsec statusall

# Restart connection
sudo ipsec down windows-to-linux
sudo ipsec up windows-to-linux

# Debug mode
sudo ipsec restart --debug-all
```
