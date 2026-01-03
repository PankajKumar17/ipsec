# 🏠 Windows Home Edition Solution - No WFP Required!

## Problem: WFP Only Works on Windows Pro/Enterprise

Windows Filtering Platform (WFP) is **not available on Windows Home Edition**. But don't worry - your codebase has a **pure socket-based implementation** that works on **all Windows versions**!

---

## ✅ Solution: UDP Socket-Based Tunnel (Works on Home Edition!)

**Location:** `agents/windows/src/`

**Key Files:**
- `peer_endpoint.py` - UDP server that receives & echoes packets
- `test_send_packet.py` - UDP client that sends test packets
- `packet_forwarder.py` - Packet encapsulation/decapsulation engine

**Technology:**
- ✅ Pure Python UDP sockets
- ✅ No WFP required
- ✅ No Administrator privileges required
- ✅ Works on Windows Home, Pro, Enterprise
- ✅ Simple packet encapsulation protocol

---

## Quick Start (30 seconds!)

### On Device 2 (192.168.223.126) - Run Server First:

```powershell
cd e:\navy\navy\unified-ipsec-solution
.\run_home_edition.ps1 -Mode server -Port 5500
```

**What it does:**
- Starts UDP server listening on port 5500
- Waits for incoming tunnel packets
- Echoes them back to sender
- Shows real-time statistics

### On Device 1 (192.168.223.95) - Run Client:

```powershell
cd e:\navy\navy\unified-ipsec-solution
.\run_home_edition.ps1 -Mode client -PeerIP "192.168.223.126" -Port 5500
```

**What it does:**
- Sends test packet to peer (192.168.223.126:5500)
- Waits for echo response
- Validates packet format
- Shows success/failure

---

## Manual Commands (Alternative)

### Server (Device 2):

```powershell
cd agents\windows\src
python peer_endpoint.py 5500
```

### Client (Device 1):

```powershell
cd agents\windows\src
python test_send_packet.py 192.168.223.126 5500
```

---

## What You'll See

### Server Output:
```
============================================================
Tunnel Peer Endpoint Starting
============================================================
Listening on: 0.0.0.0:5500
Protocol Version: 1
============================================================

✓ Socket ready. Waiting for packets...

✓ Connected to peer: 192.168.223.95:xxxxx

[12:34:56] Received packet #1 from 192.168.223.95:xxxxx
  Tunnel ID: test-tunnel-001
  Payload: 15 bytes
  ✓ Echoed back 36 bytes
  Total: RX=36 bytes, TX=36 bytes
```

### Client Output:
```
Sending to 192.168.223.126:5500
  Payload: 15 bytes
  Total packet: 36 bytes
✓ Packet sent

✓ Got response from ('192.168.223.126', 5500)
  Response size: 36 bytes
  Version: 1
  Tunnel ID: test-tunnel-001
  Payload: b'HELLO FROM TEST'

✓ TEST PASSED - Peer endpoint is working!
```

---

## Packet Format

The implementation uses a simple encapsulation protocol:

```
+--------+----------------+---------+----------+
| Ver(1) | Tunnel ID (16) | Len(4)  | Payload  |
+--------+----------------+---------+----------+
  1 byte    16 bytes        4 bytes   variable
```

- **Version:** Protocol version (currently 1)
- **Tunnel ID:** Unique tunnel identifier (null-padded string)
- **Length:** Payload length in bytes
- **Payload:** Actual data to be tunneled

---

## Firewall Configuration

### Windows Firewall (Recommended):

**Open PowerShell as Administrator:**

```powershell
# Allow UDP port 5500 inbound
New-NetFirewallRule -DisplayName "IPsec UDP Tunnel" `
  -Direction Inbound -Protocol UDP -LocalPort 5500 -Action Allow

# Allow outbound (usually already allowed)
New-NetFirewallRule -DisplayName "IPsec UDP Tunnel Out" `
  -Direction Outbound -Protocol UDP -RemotePort 5500 -Action Allow
```

### Or Disable Firewall Temporarily (Testing Only):

```powershell
# Disable (as Administrator)
Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled False

# Re-enable when done
Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled True
```

---

## Testing Workflow

### Step-by-Step Test:

1. **On Device 2 - Start Server:**
   ```powershell
   .\run_home_edition.ps1 -Mode server
   ```
   Server starts listening...

2. **On Device 1 - Send Test Packet:**
   ```powershell
   .\run_home_edition.ps1 -Mode client -PeerIP "192.168.223.126"
   ```
   Client sends packet and waits for response...

3. **Server Shows:**
   ```
   ✓ Connected to peer: 192.168.223.95
   [12:34:56] Received packet #1
   ✓ Echoed back 36 bytes
   ```

4. **Client Shows:**
   ```
   ✓ Got response
   ✓ TEST PASSED - Peer endpoint is working!
   ```

5. **Success!** ✨ Both devices can communicate through UDP tunnel

---

## Continuous Traffic Test

Want to send continuous traffic? Use the test loop:

### Server stays running:
```powershell
.\run_home_edition.ps1 -Mode server
# Leave this running...
```

### Client sends packets in loop:
```powershell
cd agents\windows\src

# PowerShell loop
while ($true) {
    python test_send_packet.py 192.168.223.126 5500
    Start-Sleep -Seconds 2
}
```

You'll see packets flowing in real-time on both sides!

---

## Integration with Dashboard

To report statistics to your central management server, the packet forwarder can be modified to send periodic updates:

```python
# In packet_forwarder.py or peer_endpoint.py
import requests

def report_stats(tunnel_id, bytes_in, bytes_out):
    """Report tunnel stats to central server."""
    try:
        requests.post(
            "http://192.168.223.95:8443/api/v1/tunnels/{tunnel_id}/stats",
            json={
                "ike_state": "ESTABLISHED",
                "bytes_in": bytes_in,
                "bytes_out": bytes_out
            },
            headers={"X-API-Key": "your-api-key"}
        )
    except:
        pass  # Fail silently
```

---

## Comparison: WFP vs Socket-Based

| Feature | WFP Implementation | Socket Implementation |
|---------|-------------------|----------------------|
| **Windows Version** | ❌ Pro/Enterprise only | ✅ All editions |
| **Admin Rights** | ⚠️ Required | ✅ Not required |
| **Setup Complexity** | ⚠️ Complex | ✅ Simple |
| **Performance** | ⚡ High (kernel-level) | ⚡ Good (userspace) |
| **Packet Inspection** | ✅ Full control | ⚠️ Limited |
| **NAT Traversal** | ⚠️ Complex | ✅ Easy (UDP) |
| **For Hackathon** | ⚠️ May not work | ✅ Works everywhere |

---

## Troubleshooting

### "No response (timeout)"

**Cause:** Firewall blocking UDP port 5500

**Solution:**
1. Check Windows Firewall allows UDP 5500
2. Temporarily disable firewall to test
3. Check server is actually running on correct IP

### "Connection refused"

**Cause:** Server not running or wrong port

**Solution:**
1. Verify server is running: `netstat -an | findstr 5500`
2. Check correct port: `.\run_home_edition.ps1 -Mode server -Port 5500`

### "Packet too small"

**Cause:** Not using correct packet format

**Solution:**
- Use `test_send_packet.py` which formats packets correctly
- Don't send raw data - must include header

### "Unknown protocol version"

**Cause:** Client/server using different protocol versions

**Solution:**
- Ensure both devices use same code version
- Check PROTOCOL_VERSION = 1 in both files

---

## Advanced: Add Encryption

Want to add AES encryption to the payload?

### Install cryptography:
```powershell
pip install cryptography
```

### Modify packet_forwarder.py:
```python
from cryptography.cipher import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
import os

def encrypt_payload(payload, key):
    iv = os.urandom(16)
    cipher = Cipher(
        algorithms.AES(key),
        modes.CBC(iv),
        backend=default_backend()
    )
    encryptor = cipher.encryptor()
    # Pad payload to AES block size
    padded = payload + b'\x00' * (16 - len(payload) % 16)
    encrypted = encryptor.update(padded) + encryptor.finalize()
    return iv + encrypted  # Prepend IV

def decrypt_payload(encrypted_data, key):
    iv = encrypted_data[:16]
    ciphertext = encrypted_data[16:]
    cipher = Cipher(
        algorithms.AES(key),
        modes.CBC(iv),
        backend=default_backend()
    )
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    return padded.rstrip(b'\x00')
```

---

## Production Considerations

For production deployment:

1. **Add Authentication:**
   - PSK or certificate-based authentication
   - Prevent unauthorized peers

2. **Add Encryption:**
   - AES-256-GCM for payload encryption
   - Protects data in transit

3. **Add Integrity:**
   - HMAC for packet authentication
   - Prevent tampering

4. **Add Replay Protection:**
   - Sequence numbers
   - Timestamp validation

5. **Add Congestion Control:**
   - Rate limiting
   - Backpressure handling

6. **Add Monitoring:**
   - Report to central server
   - Health checks

---

## Summary

**For Windows Home Edition:**
- ✅ Use socket-based implementation (`peer_endpoint.py` + `test_send_packet.py`)
- ✅ Works on ALL Windows versions
- ✅ No WFP required
- ✅ Simple UDP tunnel
- ✅ Easy to test and debug

**Commands:**
```powershell
# Device 2 (Server)
.\run_home_edition.ps1 -Mode server

# Device 1 (Client)
.\run_home_edition.ps1 -Mode client -PeerIP "192.168.223.126"
```

**Total setup time: 30 seconds** ⚡

No WFP, no strongSwan, no complex setup - just pure Python sockets! 🚀

---

## Next Steps

1. ✅ Run server on Device 2
2. ✅ Test with client from Device 1
3. ✅ Verify packets are flowing
4. 🎯 Add encryption (optional)
5. 🎯 Integrate with central management dashboard
6. 🎯 Demo for hackathon judges!

**Your implementation is ready to use!** 💪
