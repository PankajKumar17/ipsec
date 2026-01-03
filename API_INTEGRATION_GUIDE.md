# IPsec API and Frontend Integration Guide

## Overview
This document provides complete mapping of all IPsec modes, crypto suites, and their integration with the REST API and frontend dashboard.

---

## 🔒 IPsec Modes (All 6 Modes Implemented)

### 1. **ESP Tunnel Mode** (`esp-tunnel`)
- **Protocol**: ESP (50)
- **Description**: Encrypts entire IP packet with new IP header
- **Use Case**: Site-to-site VPN, Gateway-to-gateway
- **Windows Support**: ✓ Full support
- **Linux Support**: ✓ Full support (StrongSwan)
- **macOS Support**: ✓ Full support (native setkey)

### 2. **ESP Transport Mode** (`esp-transport`)
- **Protocol**: ESP (50)
- **Description**: Encrypts payload, preserves original IP header
- **Use Case**: Host-to-host, End-to-end encryption
- **Windows Support**: ✓ Full support
- **Linux Support**: ✓ Full support (StrongSwan)
- **macOS Support**: ✓ Full support (native setkey)

### 3. **AH Tunnel Mode** (`ah-tunnel`)
- **Protocol**: AH (51)
- **Description**: Authentication only, entire packet in new IP header
- **Use Case**: Authentication without encryption, compliance scenarios
- **Windows Support**: ✓ Full support
- **Linux Support**: ✓ Full support (StrongSwan)
- **macOS Support**: ✓ Full support (native setkey)

### 4. **AH Transport Mode** (`ah-transport`)
- **Protocol**: AH (51)
- **Description**: Authentication only, original IP header preserved
- **Use Case**: Host-to-host authentication
- **Windows Support**: ✓ Full support
- **Linux Support**: ✓ Full support (StrongSwan)
- **macOS Support**: ✓ Full support (native setkey)

### 5. **ESP+AH Tunnel Mode** (`esp-ah-tunnel`)
- **Protocol**: ESP (50) + AH (51)
- **Description**: Combined encryption and authentication in tunnel mode
- **Use Case**: Maximum security site-to-site VPN
- **Windows Support**: ✓ Full support
- **Linux Support**: ✓ Full support (StrongSwan)
- **macOS Support**: ✓ Full support (native setkey)

### 6. **ESP+AH Transport Mode** (`esp-ah-transport`)
- **Protocol**: ESP (50) + AH (51)
- **Description**: Combined encryption and authentication in transport mode
- **Use Case**: Maximum security host-to-host communication
- **Windows Support**: ✓ Full support
- **Linux Support**: ✓ Full support (StrongSwan)
- **macOS Support**: ✓ Full support (native setkey)

---

## 🔐 Cryptographic Suites

### Windows-Compatible Encryption Algorithms

```json
{
  "aes128": "AES-128-CBC (Recommended)",
  "aes192": "AES-192-CBC (Recommended)",
  "aes256": "AES-256-CBC (Recommended)",
  "3des": "3DES (Legacy, not recommended)",
  "aes128gcm": "AES-128-GCM (AEAD, Recommended)",
  "aes192gcm": "AES-192-GCM (AEAD, Recommended)",
  "aes256gcm": "AES-256-GCM (AEAD, Recommended)",
  "aes128gmac": "AES-128-GMAC (Auth only)",
  "aes192gmac": "AES-192-GMAC (Auth only)",
  "aes256gmac": "AES-256-GMAC (Auth only)"
}
```

### Windows-Compatible Integrity Algorithms

```json
{
  "sha1": "SHA-1 (Legacy)",
  "sha256": "SHA-256 (Recommended) ✓",
  "md5": "MD5 (Not recommended)"
}
```

**Note**: Windows does NOT support SHA-384 or SHA-512 for standard ESP/AH modes.

### Diffie-Hellman Groups

```json
{
  "dhgroup1": "Group 1 (768-bit, Legacy)",
  "dhgroup2": "Group 2 (1024-bit)",
  "dhgroup14": "Group 14 (2048-bit, Recommended) ✓",
  "dhgroup24": "Group 24 (2048-bit Modp256)",
  "ecdhp256": "Group 19 (ECP-256, Recommended)",
  "ecdhp384": "Group 20 (ECP-384, Recommended)"
}
```

---

## 📡 REST API Endpoints

### Base URL: `/api/v1`

### 1. **Get Available Crypto Options**
```http
GET /api/v1/tunnels/crypto-options
```

**Response**:
```json
{
  "status": "success",
  "options": {
    "ipsec_modes": [...],
    "encryption_algorithms": [...],
    "integrity_algorithms": [...],
    "dh_groups": [...],
    "platform_notes": {...}
  }
}
```

### 2. **Create Tunnel**
```http
POST /api/v1/tunnels
Content-Type: application/json

{
  "name": "HQ-to-Branch-Office",
  "device_id": "uuid-device-id",
  "local_address": "10.221.108.81",
  "local_subnet": "10.221.108.81/32",
  "remote_gateway": "10.221.108.85",
  "remote_subnet": "10.221.108.85/32",
  "ipsec_mode": "esp-tunnel",
  "encryption_algorithm": "aes256",
  "integrity_algorithm": "sha256",
  "dh_group": "dhgroup14",
  "auto_start": true
}
```

**Validation Rules**:
- `ipsec_mode`: Must be one of: `esp-tunnel`, `esp-transport`, `ah-tunnel`, `ah-transport`, `esp-ah-tunnel`, `esp-ah-transport`
- `encryption_algorithm`: See supported list above
- `integrity_algorithm`: `sha1`, `sha256`, or `md5` (Windows compatible)
- `dh_group`: See supported list above

**Response**:
```json
{
  "status": "success",
  "tunnel": {
    "id": "tunnel-uuid",
    "name": "HQ-to-Branch-Office",
    "ipsec_mode": "esp-tunnel",
    "encryption_algorithm": "aes256",
    "integrity_algorithm": "sha256",
    "dh_group": "dhgroup14",
    "child_state": "disconnected",
    "created_at": "2026-01-02T23:45:00Z"
  }
}
```

### 3. **List All Tunnels**
```http
GET /api/v1/tunnels?page=1&per_page=20
```

**Query Parameters**:
- `page`: Page number (default: 1)
- `per_page`: Items per page (default: 20)
- `device_id`: Filter by device UUID
- `state`: Filter by state (established, disconnected, error)

**Response**:
```json
{
  "status": "success",
  "tunnels": [
    {
      "id": "tunnel-uuid",
      "name": "HQ-to-Branch",
      "ipsec_mode": "esp-tunnel",
      "local_address": "10.221.108.81",
      "remote_gateway": "10.221.108.85",
      "encryption_algorithm": "aes256",
      "integrity_algorithm": "sha256",
      "dh_group": "dhgroup14",
      "child_state": "established",
      "bytes_in": 1048576,
      "bytes_out": 524288
    }
  ],
  "total": 10,
  "page": 1,
  "per_page": 20,
  "pages": 1
}
```

### 4. **Get Tunnel Details**
```http
GET /api/v1/tunnels/{tunnel_id}
```

### 5. **Update Tunnel**
```http
PATCH /api/v1/tunnels/{tunnel_id}
Content-Type: application/json

{
  "ipsec_mode": "esp-ah-tunnel",
  "encryption_algorithm": "aes256gcm",
  "integrity_algorithm": "sha256"
}
```

### 6. **Delete Tunnel**
```http
DELETE /api/v1/tunnels/{tunnel_id}
```

### 7. **Get Tunnel Statistics Summary**
```http
GET /api/v1/tunnels/summary
```

**Response**:
```json
{
  "status": "success",
  "summary": {
    "total": 25,
    "by_state": {
      "established": 20,
      "disconnected": 3,
      "error": 2
    },
    "total_traffic": {
      "bytes_in": 10485760,
      "bytes_out": 5242880,
      "packets_in": 10000,
      "packets_out": 5000
    }
  }
}
```

---

## 🌐 Frontend Integration

### Dashboard URL Structure

```
/                          → Main dashboard (overview)
/tunnels/create            → Create tunnel form
/tunnels/{tunnel_id}       → Tunnel details
/tunnels/{tunnel_id}/edit  → Edit tunnel
/devices                   → Device management
/monitoring                → Real-time monitoring
```

### JavaScript API Client Example

```javascript
// Get crypto options
async function getCryptoOptions() {
    const response = await fetch('/api/v1/tunnels/crypto-options');
    const data = await response.json();
    return data.options;
}

// Create tunnel
async function createTunnel(tunnelData) {
    const response = await fetch('/api/v1/tunnels', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(tunnelData)
    });
    return await response.json();
}

// List tunnels
async function listTunnels(page = 1, perPage = 20) {
    const response = await fetch(`/api/v1/tunnels?page=${page}&per_page=${perPage}`);
    return await response.json();
}

// Example: Create ESP Tunnel
const tunnelData = {
    name: "Office-VPN",
    device_id: "device-uuid",
    local_address: "10.0.1.10",
    remote_gateway: "203.0.113.50",
    local_subnet: "10.0.1.0/24",
    remote_subnet: "192.168.1.0/24",
    ipsec_mode: "esp-tunnel",
    encryption_algorithm: "aes256",
    integrity_algorithm: "sha256",
    dh_group: "dhgroup14"
};

createTunnel(tunnelData).then(result => {
    console.log('Tunnel created:', result);
});
```

---

## 🔧 Testing Examples

### Test ESP Tunnel Mode (Windows)
```powershell
# Using Python test script
python test_all_ipsec_modes.py

# Verify rule created
netsh advfirewall consec show rule name="UnifiedIPsec_Test_esp_tunnel"

# Check Quick Mode SAs
netsh advfirewall monitor show qmsa all

# Trigger negotiation
ping 10.221.108.85
```

### Test via REST API
```bash
# Create tunnel via API
curl -X POST http://localhost:5000/api/v1/tunnels \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test-Tunnel",
    "device_id": "device-uuid",
    "local_address": "10.221.108.81",
    "remote_gateway": "10.221.108.85",
    "ipsec_mode": "esp-tunnel",
    "encryption_algorithm": "aes256",
    "integrity_algorithm": "sha256",
    "dh_group": "dhgroup14"
  }'

# List all tunnels
curl http://localhost:5000/api/v1/tunnels

# Get statistics
curl http://localhost:5000/api/v1/tunnels/summary
```

---

## 📊 Wireshark Validation

### Capture ESP Packets (Protocol 50)
```
Filter: ip.proto == 50
```

### Capture AH Packets (Protocol 51)
```
Filter: ip.proto == 51
```

### Capture Combined ESP+AH
```
Filter: esp or ah
```

### Verify by IP Address
```
Filter: (ip.src == 10.221.108.81 or ip.dst == 10.221.108.81) and (esp or ah)
```

---

## ✅ Platform Support Matrix

| Feature | Windows | Linux (StrongSwan) | macOS |
|---------|---------|-------------------|-------|
| ESP Tunnel | ✓ | ✓ | ✓ |
| ESP Transport | ✓ | ✓ | ✓ |
| AH Tunnel | ✓ | ✓ | ✓ |
| AH Transport | ✓ | ✓ | ✓ |
| ESP+AH Tunnel | ✓ | ✓ | ✓ |
| ESP+AH Transport | ✓ | ✓ | ✓ |
| AES-128/192/256 | ✓ | ✓ | ✓ |
| SHA-256 | ✓ | ✓ | ✓ |
| SHA-384/512 | ✗ | ✓ | ✗ |
| GCM Modes | ✓ | ✓ | ✓ |
| DH Group 14-24 | ✓ | ✓ | ✓ |
| ECDH Groups | ✓ | ✓ | ✓ |

---

## 🚀 Quick Start

1. **Start Central Management Server**:
```bash
cd central-management
python app.py
```

2. **Access Dashboard**:
```
http://localhost:5000/
```

3. **Create First Tunnel**:
- Navigate to "Create Tunnel" page
- Select IPsec mode (e.g., ESP Tunnel)
- Configure endpoints and crypto parameters
- Click "Create Tunnel"

4. **Verify on Windows Agent**:
```powershell
# View created rules
netsh advfirewall consec show rule name=all

# Monitor SAs
netsh advfirewall monitor show qmsa all
```

---

## 📝 Notes

- **Windows Limitation**: Only SHA-1, SHA-256, and MD5 are supported by Windows netsh for standard ESP/AH modes
- **GCM Modes**: When using GCM (AEAD), the same algorithm must be used for both integrity and encryption
- **Combined Modes**: ESP+AH modes use format `ah:integrity+esp:integrity-encryption` in netsh
- **IKEv2 Recommended**: Use IKEv2 for better performance and security
- **Auto-refresh**: Dashboard auto-refreshes every 30 seconds

---

## 🔗 Related Documentation

- [IPSEC_MODES_IMPLEMENTATION.md](IPSEC_MODES_IMPLEMENTATION.md) - Technical implementation details
- [QUICK_START_MODES.md](QUICK_START_MODES.md) - Quick start guide
- [WIRESHARK_CAPTURE_GUIDE.md](WIRESHARK_CAPTURE_GUIDE.md) - Packet capture guide
