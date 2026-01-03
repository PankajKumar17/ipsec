# Linux strongSwan Setup - Step by Step Guide
# For Ubuntu/Debian Linux at 10.221.108.85

## Prerequisites
- Ubuntu/Debian Linux system
- Root/sudo access
- Network connectivity to Windows (10.221.108.81)

═══════════════════════════════════════════════════════════════

## METHOD 1: Automated Setup (Recommended)

### Step 1: Transfer Setup Script
From Windows (current machine):
```powershell
# If SSH is available
scp E:\navy\navy\unified-ipsec-solution\linux_strongswan_setup.sh user@10.221.108.85:/tmp/

# If using USB/shared folder
# Copy linux_strongswan_setup.sh to USB drive or shared location
```

### Step 2: SSH to Linux
```powershell
ssh user@10.221.108.85
```

### Step 3: Run Setup Script
```bash
cd /tmp
sudo bash linux_strongswan_setup.sh
```

═══════════════════════════════════════════════════════════════

## METHOD 2: Manual Configuration

### Step 1: Install strongSwan
```bash
sudo apt-get update
sudo apt-get install -y strongswan strongswan-pki libcharon-extra-plugins
```

### Step 2: Backup Existing Configuration
```bash
sudo cp /etc/ipsec.conf /etc/ipsec.conf.backup 2>/dev/null || true
sudo cp /etc/ipsec.secrets /etc/ipsec.secrets.backup 2>/dev/null || true
```

### Step 3: Configure /etc/ipsec.conf
```bash
sudo nano /etc/ipsec.conf
```

Copy this content:
```
config setup
    charondebug="ike 2, knl 2, cfg 2, net 2, esp 2, dmn 2, mgr 2"
    strictcrlpolicy=no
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
    dpdtimeout=120s
    ikelifetime=28800s
    lifetime=3600s
    margintime=540s
```

Save: Ctrl+O, Enter, Ctrl+X

### Step 4: Configure /etc/ipsec.secrets
```bash
sudo nano /etc/ipsec.secrets
```

Add this line:
```
10.221.108.85 10.221.108.81 : PSK "unified-ipsec-psk-2025-secure"
```

Save: Ctrl+O, Enter, Ctrl+X

### Step 5: Secure Permissions
```bash
sudo chmod 600 /etc/ipsec.secrets
sudo chown root:root /etc/ipsec.conf /etc/ipsec.secrets
```

### Step 6: Configure Firewall (if UFW is active)
```bash
# Check firewall status
sudo ufw status

# If active, allow IPsec
sudo ufw allow 500/udp
sudo ufw allow 4500/udp
sudo ufw allow proto esp
```

### Step 7: Enable IP Forwarding (if needed for routing)
```bash
sudo sysctl -w net.ipv4.ip_forward=1
echo "net.ipv4.ip_forward=1" | sudo tee -a /etc/sysctl.conf
```

### Step 8: Start strongSwan
```bash
sudo ipsec stop
sudo ipsec start
```

### Step 9: Verify Configuration
```bash
# Check syntax
sudo ipsec checkconfig

# View status
sudo ipsec status

# Detailed status
sudo ipsec statusall
```

═══════════════════════════════════════════════════════════════

## Verification Steps

### 1. Check strongSwan Service
```bash
sudo systemctl status strongswan-starter
# or
sudo service ipsec status
```

### 2. Manually Start Connection
```bash
sudo ipsec up windows-to-linux
```

### 3. Check for ESTABLISHED SA
```bash
sudo ipsec statusall | grep ESTABLISHED
```

Expected output:
```
Security Associations (1 up, 0 connecting):
  windows-to-linux[1]: ESTABLISHED 5 seconds ago
    10.221.108.85[10.221.108.85]...10.221.108.81[10.221.108.81]
```

### 4. Test Ping to Windows
```bash
ping -c 4 10.221.108.81
```

Expected: Ping successful with low latency

### 5. Verify ESP Traffic
```bash
# View IPsec statistics
sudo ipsec statusall

# Look for ESP SAs
sudo ip xfrm state
sudo ip xfrm policy
```

### 6. Monitor Logs in Real-Time
```bash
sudo tail -f /var/log/syslog | grep charon
```

═══════════════════════════════════════════════════════════════

## Troubleshooting

### Issue 1: No ESTABLISHED Connection
**Check logs:**
```bash
sudo tail -100 /var/log/syslog | grep charon
sudo journalctl -u strongswan-starter -n 50
```

**Common causes:**
- PSK mismatch (check /etc/ipsec.secrets)
- Firewall blocking UDP 500/4500
- Network connectivity issue
- Windows rule not active

**Solution:**
```bash
# Restart with debug
sudo ipsec restart
sudo ipsec up windows-to-linux
```

### Issue 2: Connection Timeout
**Check network:**
```bash
ping 10.221.108.81
traceroute 10.221.108.81
```

**Check firewall:**
```bash
sudo iptables -L -n | grep 500
sudo iptables -L -n | grep 4500
```

### Issue 3: Wrong Crypto Algorithms
**Error:** "no matching proposal found"

**Check configuration:**
```bash
sudo ipsec statusall | grep algorithms
```

**Fix:** Ensure ike= and esp= match Windows:
- Windows: ESP:SHA256-AES256
- Linux: esp=aes256-sha256!

### Issue 4: PSK Authentication Failed
**Error:** "AUTHENTICATION_FAILED"

**Check PSK:**
```bash
sudo cat /etc/ipsec.secrets
```

Should match Windows PSK: `unified-ipsec-psk-2025-secure`

**Fix permissions:**
```bash
sudo chmod 600 /etc/ipsec.secrets
```

═══════════════════════════════════════════════════════════════

## Testing Checklist

After configuration:

- [ ] strongSwan service running
- [ ] ipsec.conf syntax valid (ipsec checkconfig)
- [ ] Connection shows ESTABLISHED
- [ ] Ping to Windows (10.221.108.81) works
- [ ] ESP SAs visible (ip xfrm state)
- [ ] No errors in logs
- [ ] Windows shows matching SAs

═══════════════════════════════════════════════════════════════

## Useful Commands Reference

```bash
# Service management
sudo systemctl start strongswan-starter
sudo systemctl stop strongswan-starter
sudo systemctl restart strongswan-starter
sudo systemctl status strongswan-starter

# IPsec control
sudo ipsec start
sudo ipsec stop
sudo ipsec restart
sudo ipsec reload

# Connection management
sudo ipsec up windows-to-linux
sudo ipsec down windows-to-linux

# Status and debugging
sudo ipsec status
sudo ipsec statusall
sudo ipsec statusall | grep ESTABLISHED
sudo ipsec checkconfig

# View SAs
sudo ip xfrm state
sudo ip xfrm policy

# Logs
sudo tail -f /var/log/syslog | grep charon
sudo journalctl -u strongswan-starter -f

# Configuration check
sudo ipsec secrets
sudo cat /etc/ipsec.conf
sudo cat /etc/ipsec.secrets
```

═══════════════════════════════════════════════════════════════

## Next Steps After Linux Configuration

1. **Verify on Windows:**
   ```powershell
   netsh advfirewall monitor show mmsa all
   netsh advfirewall monitor show qmsa all
   ping 10.221.108.85
   ```

2. **Capture with Wireshark:**
   - Start capture on Windows network interface
   - Filter: `esp or isakmp or udp.port==500`
   - Ping from Windows: `ping 10.221.108.85`
   - Look for ISAKMP and ESP packets

3. **Performance Testing:**
   ```bash
   # Linux as iperf3 server
   sudo apt-get install iperf3
   iperf3 -s
   
   # Windows as client
   iperf3 -c 10.221.108.85 -t 30
   ```

4. **Save Wireshark Capture:**
   - Save as: `windows_linux_ipsec_capture.pcap`
   - Include in hackathon documentation

═══════════════════════════════════════════════════════════════

## Configuration Files Location

Pre-configured files available at:
- E:\navy\navy\unified-ipsec-solution\configs\linux\ipsec.conf
- E:\navy\navy\unified-ipsec-solution\configs\linux\ipsec.secrets

═══════════════════════════════════════════════════════════════
