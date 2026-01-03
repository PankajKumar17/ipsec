# IPsec Modes Implementation Guide

## ✅ Implementation Complete!

All IPsec modes have been implemented across all platforms. This document provides a comprehensive guide to the implementation and usage.

---

## 📋 Supported IPsec Modes

### 1. ESP Tunnel Mode ✅
**Description:** Encrypts entire IP packet and adds new IP header  
**Use Case:** Site-to-site VPNs, remote offices  
**Security:** Provides confidentiality and integrity  
**Protocol:** ESP (IP Protocol 50)

### 2. ESP Transport Mode ✅
**Description:** Encrypts only payload, preserves original IP header  
**Use Case:** Host-to-host communication  
**Security:** Provides confidentiality and integrity  
**Protocol:** ESP (IP Protocol 50)

### 3. AH Tunnel Mode ✅
**Description:** Authentication only, entire packet in new IP header  
**Use Case:** Where encryption is prohibited but authentication needed  
**Security:** Provides integrity and authentication only  
**Protocol:** AH (IP Protocol 51)

### 4. AH Transport Mode ✅
**Description:** Authentication only, original IP header preserved  
**Use Case:** Host-to-host authentication without encryption  
**Security:** Provides integrity and authentication only  
**Protocol:** AH (IP Protocol 51)

### 5. ESP+AH Tunnel Mode ✅
**Description:** Combined encryption and authentication in tunnel  
**Use Case:** Maximum security for site-to-site VPNs  
**Security:** Provides confidentiality, integrity, and authentication  
**Protocol:** ESP + AH (IP Protocols 50 + 51)

### 6. ESP+AH Transport Mode ✅
**Description:** Combined encryption and authentication in transport  
**Use Case:** Maximum security for host-to-host  
**Security:** Provides confidentiality, integrity, and authentication  
**Protocol:** ESP + AH (IP Protocols 50 + 51)

---

## 🖥️ Platform-Specific Implementations

### Windows (WFP-based)
**File:** `agents/windows/src/ipsec_wfp.py`

**Features:**
- Native Windows Filtering Platform integration
- PowerShell netsh commands
- All 6 modes supported
- Configurable crypto suites (AES-128/256, SHA-256/384/512)
- Support for DH groups 2, 14, 15, 16, 19, 20, 21

**Usage:**
```python
from agents.windows.src.ipsec_wfp import WFPIPsecManager, IPsecMode, CryptoSuite

manager = WFPIPsecManager()
manager.create_ipsec_connection_security_rule(
    rule_name="Test-ESP-Tunnel",
    local_ip="10.221.108.81",
    remote_ip="10.221.108.85",
    psk="your-psk-here",
    mode=IPsecMode.ESP_TUNNEL,
    crypto_suite=CryptoSuite.ESP_AES256_SHA256
)
```

**Test Script:** `test_all_ipsec_modes.py`

### Linux (StrongSwan)
**Files:** 
- `agents/linux/src/strongswan_manager.py`
- `agents/linux/src/strongswan_config_generator.py`

**Features:**
- StrongSwan daemon integration via VICI
- swanctl configuration generation
- All 6 modes supported
- Flexible crypto algorithm selection

**Usage:**
```python
from agents.linux.src.strongswan_config_generator import StrongSwanConfigGenerator, IPsecMode

generator = StrongSwanConfigGenerator()
config = generator.generate_connection_config(
    conn_name="test_esp_tunnel",
    local_ip="10.221.108.85",
    remote_ip="10.221.108.81",
    mode=IPsecMode.ESP_TUNNEL,
    psk="your-psk-here"
)
```

### macOS (setkey/Network Extension)
**File:** `agents/macos/src/ipsec_manager_modes.py`

**Features:**
- Native macOS setkey commands
- Manual Security Association Database (SAD) configuration
- All 6 modes supported
- Compatible with Network Extension Framework

**Usage:**
```python
from agents.macos.src.ipsec_manager_modes import MacOSIPsecManager, IPsecMode

manager = MacOSIPsecManager()
manager.create_ipsec_policy(
    policy_name="test_esp_tunnel",
    local_ip="10.221.108.173",
    remote_ip="10.221.108.81",
    mode=IPsecMode.ESP_TUNNEL,
    psk="your-psk-here"
)
```

---

## 🌐 Central Management Integration

### Database Schema Updates
**File:** `central-management/models/tunnel.py`

**New Fields:**
- `ipsec_mode`: Enum field for mode selection
- `encryption_algorithm`: String field (aes128, aes256, etc.)
- `integrity_algorithm`: String field (sha256, sha384, sha512)
- `dh_group`: String field (modp2048, modp3072, ecp256, etc.)

### API Endpoints
**File:** `central-management/api/tunnels.py`

**POST `/api/v1/tunnels`**
Creates a new tunnel with mode selection:
```json
{
  "name": "HQ-to-Branch",
  "device_id": "device-uuid",
  "local_address": "10.221.108.81",
  "remote_gateway": "10.221.108.85",
  "ipsec_mode": "esp-tunnel",
  "encryption_algorithm": "aes256",
  "integrity_algorithm": "sha256",
  "dh_group": "modp2048"
}
```

### Web Dashboard
**File:** `central-management/templates/create_tunnel.html`

**Features:**
- Visual mode selector with 6 cards
- Crypto parameter dropdowns
- Real-time mode validation
- Responsive design
- Color-coded mode badges

**Access:** Navigate to `/create-tunnel` in web dashboard

---

## 🧪 Testing

### Windows Test Script
```powershell
# Run as Administrator
python test_all_ipsec_modes.py
```

**Tests:**
- ESP Tunnel Mode
- ESP Transport Mode
- AH Tunnel Mode
- AH Transport Mode
- ESP+AH Tunnel Mode
- ESP+AH Transport Mode
- Multiple crypto suites

### Linux Test Script
```bash
sudo python3 agents/linux/src/strongswan_config_generator.py
```

### macOS Test Script
```bash
sudo python3 agents/macos/src/ipsec_manager_modes.py
```

### Cross-Platform Test
1. Set up Windows device with ESP Tunnel mode
2. Set up Linux device with matching configuration
3. Initiate tunnel from either side
4. Verify with `netsh advfirewall monitor show qmsa all` (Windows)
5. Verify with `sudo ipsec statusall` (Linux)

---

## 📊 Cryptographic Options

### Encryption Algorithms
| Algorithm | Key Size | Mode | Performance | Security |
|-----------|----------|------|-------------|----------|
| AES-128-CBC | 128-bit | Block | Fast | Good |
| AES-256-CBC | 256-bit | Block | Medium | Excellent |
| AES-128-GCM | 128-bit | AEAD | Fast | Good |
| AES-256-GCM | 256-bit | AEAD | Medium | Excellent |
| ChaCha20-Poly1305 | 256-bit | AEAD | Very Fast | Excellent |

### Integrity Algorithms
| Algorithm | Hash Size | Security |
|-----------|-----------|----------|
| SHA-256 | 256-bit | Good |
| SHA-384 | 384-bit | Better |
| SHA-512 | 512-bit | Best |

### Diffie-Hellman Groups
| Group | Type | Strength | Performance |
|-------|------|----------|-------------|
| 14 (modp2048) | MODP | 2048-bit | Good |
| 15 (modp3072) | MODP | 3072-bit | Better |
| 16 (modp4096) | MODP | 4096-bit | Best |
| 19 (ecp256) | ECC | 256-bit | Fast |
| 20 (ecp384) | ECC | 384-bit | Faster |
| 21 (ecp521) | ECC | 521-bit | Very Fast |

---

## 🔧 Configuration Examples

### Example 1: High Security (ESP+AH Tunnel)
```json
{
  "ipsec_mode": "esp-ah-tunnel",
  "encryption_algorithm": "aes256",
  "integrity_algorithm": "sha512",
  "dh_group": "ecp384"
}
```

### Example 2: Balanced (ESP Tunnel)
```json
{
  "ipsec_mode": "esp-tunnel",
  "encryption_algorithm": "aes256",
  "integrity_algorithm": "sha256",
  "dh_group": "modp2048"
}
```

### Example 3: Performance (ESP Transport with GCM)
```json
{
  "ipsec_mode": "esp-transport",
  "encryption_algorithm": "aes128gcm",
  "integrity_algorithm": "sha256",
  "dh_group": "ecp256"
}
```

### Example 4: Authentication Only (AH Transport)
```json
{
  "ipsec_mode": "ah-transport",
  "encryption_algorithm": "none",
  "integrity_algorithm": "sha384",
  "dh_group": "modp3072"
}
```

---

## 📖 Mode Selection Guidelines

### When to Use ESP Tunnel Mode
✅ Site-to-site VPNs  
✅ Remote office connections  
✅ NAT traversal required  
✅ Full packet encryption needed

### When to Use ESP Transport Mode
✅ Host-to-host connections  
✅ No NAT in path  
✅ Lower overhead needed  
✅ End-to-end encryption

### When to Use AH Modes
✅ Encryption prohibited by policy  
✅ Authentication-only requirements  
✅ Header integrity verification needed  
⚠️ Does not work with NAT

### When to Use ESP+AH Combined
✅ Maximum security required  
✅ Defense in depth strategy  
✅ Compliance requirements  
⚠️ Higher overhead

---

## 🔍 Troubleshooting

### Windows
```powershell
# View connection security rules
netsh advfirewall consec show rule name=all

# View Main Mode SAs
netsh advfirewall monitor show mmsa all

# View Quick Mode SAs
netsh advfirewall monitor show qmsa all

# Enable IPsec logging
netsh advfirewall set allprofiles logging filename %systemroot%\system32\logfiles\firewall\pfirewall.log
```

### Linux
```bash
# Check StrongSwan status
sudo systemctl status strongswan

# View SAs
sudo ipsec statusall

# View logs
sudo tail -f /var/log/syslog | grep charon

# Test configuration
sudo swanctl --load-all
```

### macOS
```bash
# View Security Associations
sudo setkey -D

# View Security Policies
sudo setkey -DP

# View racoon logs
sudo tail -f /var/log/system.log | grep racoon
```

---

## 📝 API Integration Example

```python
import requests

# Create tunnel via API
response = requests.post(
    'http://localhost:8443/api/v1/tunnels',
    json={
        'name': 'Production-Tunnel',
        'device_id': 'abc-123-device-id',
        'local_address': '10.221.108.81',
        'remote_gateway': '10.221.108.85',
        'ipsec_mode': 'esp-tunnel',
        'encryption_algorithm': 'aes256',
        'integrity_algorithm': 'sha256',
        'dh_group': 'modp2048',
        'auto_start': True
    }
)

print(response.json())
```

---

## ✅ Verification Checklist

- [x] ESP Tunnel Mode implemented on Windows
- [x] ESP Transport Mode implemented on Windows
- [x] AH Tunnel Mode implemented on Windows
- [x] AH Transport Mode implemented on Windows
- [x] ESP+AH Tunnel Mode implemented on Windows
- [x] ESP+AH Transport Mode implemented on Windows
- [x] Linux StrongSwan configuration generator created
- [x] macOS setkey implementation created
- [x] Central management API updated with mode support
- [x] Database schema includes IPsec mode fields
- [x] Web dashboard UI for mode selection created
- [x] Test scripts created for all platforms
- [x] Documentation completed

---

## 🎯 Next Steps

1. **Test Cross-Platform Interoperability**
   - Windows ↔ Linux tunnel
   - Windows ↔ macOS tunnel
   - Linux ↔ macOS tunnel

2. **Performance Benchmarking**
   - Measure latency for each mode
   - Measure throughput for each crypto suite
   - Compare overhead across modes

3. **Wireshark Validation**
   - Capture ESP packets
   - Capture AH packets
   - Verify encryption in use

4. **Production Deployment**
   - Deploy agents to multiple devices
   - Configure via central dashboard
   - Monitor tunnel establishment

---

## 📚 References

- RFC 4301 - Security Architecture for the Internet Protocol
- RFC 4303 - IP Encapsulating Security Payload (ESP)
- RFC 4302 - IP Authentication Header (AH)
- RFC 5996 - Internet Key Exchange Protocol Version 2 (IKEv2)
- Windows IPsec Documentation: https://docs.microsoft.com/en-us/windows/security/threat-protection/windows-firewall/ipsec
- StrongSwan Documentation: https://docs.strongswan.org/
- macOS Network Extension: https://developer.apple.com/documentation/networkextension

---

**Implementation Date:** January 2, 2026  
**Status:** ✅ Complete  
**Version:** 1.0.0
