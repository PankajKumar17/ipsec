# IPsec Tunnel Setup Guide
## Between 192.168.223.95 and 192.168.223.126

This guide will help you establish IPsec tunnels between your two devices and monitor traffic on the central management server.

---

## Quick Start

### Step 1: Run Setup Script

On any device with Python and network access to both devices:

```bash
python setup_tunnel_demo.py
```

This script will:
- Register both devices with the central management server
- Create a tunnel configuration
- Generate strongSwan configuration files for both devices

---

## Device Configuration

### Device 1 (192.168.223.95) - Gateway

#### Install strongSwan

**Windows:**
1. Download strongSwan from: https://www.strongswan.org/download.html
2. Install to: `C:\Program Files\strongSwan`
3. During installation, select "Install service"

**Linux:**
```bash
sudo apt-get update
sudo apt-get install strongswan strongswan-pki libstrongswan-standard-plugins
```

#### Configure IPsec

**Windows:** Edit `C:\Program Files\strongSwan\etc\ipsec.conf`  
**Linux:** Edit `/etc/ipsec.conf`

```conf
config setup
    charondebug="ike 2, knl 2, cfg 2, net 2"
    uniqueids=no

conn demo-tunnel
    auto=start
    type=tunnel
    keyexchange=ikev2
    
    # Local (Device 1)
    left=192.168.223.95
    leftsubnet=192.168.223.95/32
    leftid=device1
    leftauth=psk
    
    # Remote (Device 2)
    right=192.168.223.126
    rightsubnet=192.168.223.126/32
    rightid=device2
    rightauth=psk
    
    # Phase 1 (IKE)
    ike=aes256-sha256-modp2048!
    
    # Phase 2 (ESP)
    esp=aes256-sha256!
    
    # Lifetime
    ikelifetime=24h
    lifetime=8h
    
    # DPD
    dpdaction=restart
    dpddelay=30s
```

#### Configure Pre-Shared Key

**Windows:** Edit `C:\Program Files\strongSwan\etc\ipsec.secrets`  
**Linux:** Edit `/etc/ipsec.secrets`

```
device1 device2 : PSK "ChangeThisStrongPreSharedKey123!@#"
```

**Important:** Change the PSK to a strong random value in production!

---

### Device 2 (192.168.223.126) - Client

#### Install strongSwan

Follow the same installation instructions as Device 1 above.

#### Configure IPsec

**Windows:** Edit `C:\Program Files\strongSwan\etc\ipsec.conf`  
**Linux:** Edit `/etc/ipsec.conf`

```conf
config setup
    charondebug="ike 2, knl 2, cfg 2, net 2"
    uniqueids=no

conn demo-tunnel
    auto=start
    type=tunnel
    keyexchange=ikev2
    
    # Local (Device 2)
    left=192.168.223.126
    leftsubnet=192.168.223.126/32
    leftid=device2
    leftauth=psk
    
    # Remote (Device 1)
    right=192.168.223.95
    rightsubnet=192.168.223.95/32
    rightid=device1
    rightauth=psk
    
    # Phase 1 (IKE)
    ike=aes256-sha256-modp2048!
    
    # Phase 2 (ESP)
    esp=aes256-sha256!
    
    # Lifetime
    ikelifetime=24h
    lifetime=8h
    
    # DPD
    dpdaction=restart
    dpddelay=30s
```

#### Configure Pre-Shared Key

**Windows:** Edit `C:\Program Files\strongSwan\etc\ipsec.secrets`  
**Linux:** Edit `/etc/ipsec.secrets`

```
device2 device1 : PSK "ChangeThisStrongPreSharedKey123!@#"
```

**Important:** Use the SAME PSK on both devices!

---

## Start IPsec Service

### Device 1 (192.168.223.95)

**Windows:**
1. Open Services (`Win+R` → `services.msc`)
2. Find "strongSwan IPsec Service"
3. Right-click → Start (or Restart if already running)

**Linux:**
```bash
sudo systemctl restart strongswan
sudo systemctl enable strongswan  # Auto-start on boot
```

### Device 2 (192.168.223.126)

**Windows:**
1. Open Services (`Win+R` → `services.msc`)
2. Find "strongSwan IPsec Service"
3. Right-click → Start (or Restart if already running)

**Linux:**
```bash
sudo systemctl restart strongswan
sudo systemctl enable strongswan  # Auto-start on boot
```

---

## Verify Tunnel Establishment

### Check Tunnel Status

**Windows:**
```cmd
cd "C:\Program Files\strongSwan\bin"
ipsec.exe statusall
```

**Linux:**
```bash
sudo ipsec statusall
```

You should see output like:
```
Security Associations (1 up, 0 connecting):
demo-tunnel[1]: ESTABLISHED 12 seconds ago, 192.168.223.95[device1]...192.168.223.126[device2]
demo-tunnel{1}:  INSTALLED, TUNNEL, reqid 1, ESP SPIs: c12345678_i c87654321_o
demo-tunnel{1}:   192.168.223.95/32 === 192.168.223.126/32
```

### Check Logs

**Windows:**
- Check: `C:\Program Files\strongSwan\var\log\charon.log`

**Linux:**
```bash
sudo journalctl -u strongswan -f  # Follow logs in real-time
```

---

## Test Traffic Through Tunnel

### Method 1: ICMP Ping

From Device 1, ping Device 2:
```bash
ping 192.168.223.126 -n 10
```

From Device 2, ping Device 1:
```bash
ping 192.168.223.95 -n 10
```

### Method 2: Use Test Script

#### On Device 2 (192.168.223.126) - Run as Server:

```bash
python test_tunnel_traffic.py
# Choose option: 1 (Run as SERVER)
```

This will start TCP and UDP echo servers.

#### On Device 1 (192.168.223.95) - Run as Client:

```bash
python test_tunnel_traffic.py
# Choose option: 2 (Run as CLIENT)
```

This will:
- Send ICMP pings
- Send TCP test data
- Send UDP test data
- Monitor tunnel traffic in real-time

### Method 3: Manual Testing

#### Start a simple server on Device 2:

**Python HTTP Server:**
```bash
python -m http.server 8080
```

**netcat listener:**
```bash
nc -l -p 5000
```

#### Connect from Device 1:

**HTTP:**
```bash
curl http://192.168.223.126:8080
```

**netcat:**
```bash
echo "Hello through tunnel!" | nc 192.168.223.126 5000
```

---

## Monitor on Central Management Server

### View in Dashboard

1. Open browser: http://192.168.223.95:8443
2. Go to **Tunnels** tab
3. You should see your tunnel listed with status
4. Click on the tunnel to see detailed statistics

### API Monitoring

**Get all tunnels:**
```bash
curl http://192.168.223.95:8443/api/v1/tunnels
```

**Get tunnel statistics:**
```bash
curl http://192.168.223.95:8443/api/v1/tunnels/<tunnel-id>/status
```

**Real-time monitoring with script:**
```bash
python test_tunnel_traffic.py
# Choose option: 3 (Monitor only)
```

---

## Traffic Encryption Verification

### Capture Traffic with tcpdump/Wireshark

**On Device 1 or Device 2:**

```bash
# Linux
sudo tcpdump -i any -n esp

# Windows (with Wireshark installed)
"C:\Program Files\Wireshark\tshark.exe" -i "Ethernet" -f "esp"
```

You should see ESP (Encapsulating Security Payload) packets:
```
IP 192.168.223.95 > 192.168.223.126: ESP(spi=0xc12345678,seq=0x1)
```

### Verify Encryption

1. Capture packets during ping:
   ```bash
   sudo tcpdump -i any -n -X host 192.168.223.126
   ```

2. You should see encrypted ESP packets, NOT plain ICMP packets
3. The payload will appear as random encrypted data

---

## Troubleshooting

### Tunnel Not Establishing

1. **Check firewall rules:**
   - Allow UDP 500 (IKE)
   - Allow UDP 4500 (NAT-T)
   - Allow ESP protocol (IP protocol 50)

   **Windows Firewall:**
   ```powershell
   New-NetFirewallRule -DisplayName "IPsec IKE" -Direction Inbound -Protocol UDP -LocalPort 500 -Action Allow
   New-NetFirewallRule -DisplayName "IPsec NAT-T" -Direction Inbound -Protocol UDP -LocalPort 4500 -Action Allow
   New-NetFirewallRule -DisplayName "IPsec ESP" -Direction Inbound -Protocol 50 -Action Allow
   ```

   **Linux iptables:**
   ```bash
   sudo iptables -A INPUT -p udp --dport 500 -j ACCEPT
   sudo iptables -A INPUT -p udp --dport 4500 -j ACCEPT
   sudo iptables -A INPUT -p esp -j ACCEPT
   ```

2. **Verify PSK matches:**
   - Both devices must have identical PSK in ipsec.secrets
   - Check for typos, extra spaces

3. **Check network connectivity:**
   ```bash
   ping 192.168.223.126  # From Device 1
   ping 192.168.223.95   # From Device 2
   ```

4. **Review logs:**
   - Look for "no proposal found" → IKE/ESP algorithm mismatch
   - Look for "authentication failed" → PSK mismatch
   - Look for "cannot reach peer" → Network/firewall issue

### Traffic Not Going Through Tunnel

1. **Verify tunnel is ESTABLISHED:**
   ```bash
   ipsec statusall
   ```

2. **Check routing:**
   ```bash
   # Windows
   route print
   
   # Linux
   ip route show
   ```

3. **Test with traffic selectors:**
   - Make sure your traffic matches the tunnel selectors (subnets)
   - Current config: 192.168.223.95/32 ↔ 192.168.223.126/32
   - Only traffic between these exact IPs will use the tunnel

### Performance Issues

1. **Reduce logging verbosity:**
   - Edit ipsec.conf, change `charondebug` to:
     ```conf
     charondebug="ike 1, knl 1, cfg 0, net 0"
     ```

2. **Check CPU usage:**
   - Encryption is CPU-intensive
   - AES-NI hardware acceleration helps significantly

3. **Optimize algorithms:**
   - Use AES-128 instead of AES-256 for better performance
   - Update esp= line: `esp=aes128-sha256!`

---

## Advanced Configuration

### Use Certificate Authentication (Instead of PSK)

#### Generate CA and Certificates:

```bash
# Create CA
ipsec pki --gen --type rsa --size 4096 --outform pem > caKey.pem
ipsec pki --self --ca --lifetime 3650 --in caKey.pem --type rsa \
    --dn "CN=VPN CA" --outform pem > caCert.pem

# Generate Device 1 certificate
ipsec pki --gen --type rsa --size 2048 --outform pem > device1Key.pem
ipsec pki --req --type priv --in device1Key.pem --dn "CN=device1" \
    --san device1 --outform pem > device1Req.pem
ipsec pki --issue --lifetime 730 --cacert caCert.pem --cakey caKey.pem \
    --type pkcs10 --in device1Req.pem --serial 01 --outform pem > device1Cert.pem

# Generate Device 2 certificate
ipsec pki --gen --type rsa --size 2048 --outform pem > device2Key.pem
ipsec pki --req --type priv --in device2Key.pem --dn "CN=device2" \
    --san device2 --outform pem > device2Req.pem
ipsec pki --issue --lifetime 730 --cacert caCert.pem --cakey caKey.pem \
    --type pkcs10 --in device2Req.pem --serial 02 --outform pem > device2Cert.pem
```

#### Update ipsec.conf:

Change `leftauth=psk` to `leftauth=pubkey` and `rightauth=psk` to `rightauth=pubkey`.

#### Update ipsec.secrets:

Replace PSK line with:
```
: RSA device1Key.pem
```

### Monitor with Prometheus & Grafana

The central management server can export metrics for Prometheus:

```bash
# Start Prometheus & Grafana
cd configs
docker-compose up -d

# Access Grafana: http://192.168.223.95:3000
# Default login: admin/admin
```

---

## Production Checklist

- [ ] Change PSK to strong random value (>20 characters)
- [ ] Enable firewall rules for IPsec (UDP 500, 4500, ESP)
- [ ] Reduce logging verbosity in production
- [ ] Set up certificate-based authentication
- [ ] Configure automatic tunnel recovery (dpdaction=restart)
- [ ] Monitor tunnel health via central server
- [ ] Set up alerts for tunnel failures
- [ ] Document network topology
- [ ] Test failover scenarios
- [ ] Backup configuration files

---

## Support

For issues or questions:
1. Check logs: `/var/log/charon.log` or Windows Event Viewer
2. Verify configuration with: `ipsec checkconfig`
3. Test IKE negotiation: `ipsec up demo-tunnel`
4. View active SAs: `ipsec statusall`

---

## References

- strongSwan Documentation: https://docs.strongswan.org/
- IPsec RFCs: RFC 4301, RFC 4302, RFC 4303
- IKEv2 RFC: RFC 7296
- Central Management API: http://192.168.223.95:8443/api/v1/
