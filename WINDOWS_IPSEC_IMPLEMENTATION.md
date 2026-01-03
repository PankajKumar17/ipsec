# Windows IPsec Implementation Guide

## Overview

This implementation uses **Windows native IKEv2 IPsec** to create encrypted tunnels with ESP (Encapsulating Security Payload) in tunnel mode.

## Components

### 1. IKEv2 Manager (`agents/windows/src/ipsec_ikev2_manager.py`)
- Creates IKEv2 VPN connections using PowerShell
- Configures IPsec policies (encryption, integrity, DH group)
- Manages tunnel lifecycle (connect, disconnect, status)
- Supports both PSK and certificate authentication

### 2. Certificate Generation (`generate_certificates.py`)
- Generates CA certificate (10-year validity)
- Generates device certificates for all peers
- Creates PFX files for Windows
- Generates installation scripts for each OS

### 3. Test Script (`test_windows_ipsec.py`)
- Creates test tunnels to all peer devices
- Tests connectivity and encryption
- Provides verification commands

## Quick Start

### Step 1: Generate Certificates

```powershell
# Run as Administrator
cd E:\navy\navy\unified-ipsec-solution
python generate_certificates.py
```

This creates:
- CA certificate in `certificates/ca/`
- Device certificates in `certificates/windows/`, `certificates/linux/`, `certificates/macos/`
- Installation scripts for each OS

### Step 2: Install Certificates on Windows

```powershell
# Run as Administrator
cd certificates
.\install_windows_certs.ps1
```

Verify installation:
```powershell
certutil -store Root  # Verify CA cert
certutil -store My    # Verify device cert
```

### Step 3: Create IPsec Tunnels

```powershell
# Run as Administrator
python test_windows_ipsec.py
```

This creates 3 IKEv2 tunnels:
- `IPsec_to_CYANIDE902` → 10.221.108.1 (Windows peer)
- `IPsec_to_MacOS` → 10.221.108.173 (MacOS peer)
- `IPsec_to_Linux` → 10.221.108.85 (Linux peer)

### Step 4: Verify Tunnels

```powershell
# List VPN connections
Get-VpnConnection

# View IPsec configuration
Get-VpnConnection -Name "IPsec_to_Linux" | Format-List

# Connect to tunnel
rasdial IPsec_to_Linux

# View Security Associations (when connected)
Get-NetIPsecMainModeSA
Get-NetIPsecQuickModeSA

# View IPsec statistics
netsh ipsec dynamic show all
```

## IPsec Configuration

### Encryption Algorithms
- **AES-256-CBC** - Strong symmetric encryption
- **AES-128-CBC** - Fast symmetric encryption
- **AES-256-GCM** - Authenticated encryption (faster)

### Integrity Algorithms
- **SHA-384** - Strong hash (default)
- **SHA-256** - Standard hash
- **SHA-512** - Strongest hash

### Diffie-Hellman Groups
- **Group 14 (DH14)** - 2048-bit MODP (default)
- **ECP256 (DH19)** - 256-bit Elliptic Curve
- **ECP384 (DH20)** - 384-bit Elliptic Curve

### IPsec Modes
- **ESP Tunnel Mode** ✓ Implemented (default)
- **ESP Transport Mode** - Future work
- **AH Mode** - Future work

## Authentication Methods

### 1. Pre-Shared Key (PSK) - Implemented ✓
```python
ikev2_mgr.create_ipsec_tunnel(
    connection_name="IPsec_Tunnel",
    remote_gateway="10.221.108.85",
    psk="unified-ipsec-psk-2025-secure",
    encryption="AES256",
    integrity="SHA384"
)
```

### 2. Certificate-Based - Partial
```python
ikev2_mgr.create_ipsec_tunnel(
    connection_name="IPsec_Tunnel",
    remote_gateway="10.221.108.85",
    certificate_thumbprint="ABCD1234...",
    encryption="AES256",
    integrity="SHA384"
)
```

## Testing and Verification

### 1. Wireshark Capture
```
1. Start Wireshark on network interface
2. Filter: esp or isakmp or udp.port==500 or udp.port==4500
3. Connect to tunnel: rasdial IPsec_to_Linux
4. Send traffic: ping 10.221.108.85
5. Observe:
   - ISAKMP packets (UDP 500) - IKE negotiation
   - ESP packets (IP Protocol 50) - Encrypted data
   - Encrypted payload (not visible in clear text)
```

### 2. Performance Testing
```powershell
# Latency test
ping -n 100 10.221.108.85

# Bandwidth test (requires iperf3)
iperf3 -c 10.221.108.85 -t 30
```

### 3. Security Association Inspection
```powershell
# View Main Mode SAs (Phase 1)
Get-NetIPsecMainModeSA | Format-List

# View Quick Mode SAs (Phase 2)
Get-NetIPsecQuickModeSA | Format-List

# View detailed IPsec statistics
netsh ipsec dynamic show all
```

## Troubleshooting

### Connection Fails
```powershell
# Check VPN connection status
Get-VpnConnection -Name "IPsec_to_Linux"

# View event logs
Get-WinEvent -LogName "Application" -Source "RasClient" -MaxEvents 20

# Check firewall rules
netsh advfirewall show allprofiles

# Verify remote peer is listening
Test-NetConnection -ComputerName 10.221.108.85 -Port 500
```

### Certificate Issues
```powershell
# Verify certificates
certutil -store Root | findstr "Unified"
certutil -store My | findstr "LAPTOP"

# Re-import if needed
Import-Certificate -FilePath ca-cert.pem -CertStoreLocation Cert:\LocalMachine\Root
Import-PfxCertificate -FilePath device.pfx -CertStoreLocation Cert:\LocalMachine\My
```

### PSK Authentication Fails
- Verify PSK is exactly the same on both peers
- Check IKEv2 is enabled on remote peer
- Verify UDP ports 500 and 4500 are not blocked

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Windows IKEv2 Stack                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌───────────────┐         ┌──────────────────────┐        │
│  │  Application  │────────▶│  IKEv2 Manager      │        │
│  │  (Python)     │         │  (ipsec_ikev2_*.py) │        │
│  └───────────────┘         └──────────────────────┘        │
│         │                           │                       │
│         ▼                           ▼                       │
│  ┌───────────────────────────────────────────────┐         │
│  │         PowerShell / RasDial API              │         │
│  └───────────────────────────────────────────────┘         │
│         │                           │                       │
│         ▼                           ▼                       │
│  ┌───────────────┐         ┌──────────────────────┐        │
│  │  IKEv2        │         │  IPsec Policy        │        │
│  │  (Phase 1/2)  │────────▶│  (Main/Quick Mode)   │        │
│  └───────────────┘         └──────────────────────┘        │
│         │                           │                       │
│         ▼                           ▼                       │
│  ┌───────────────────────────────────────────────┐         │
│  │         Windows Filtering Platform (WFP)      │         │
│  └───────────────────────────────────────────────┘         │
│         │                           │                       │
│         ▼                           ▼                       │
│  ┌───────────────┐         ┌──────────────────────┐        │
│  │  ESP Tunnel   │────────▶│  Network Interface   │        │
│  │  (Encrypted)  │         │  (Ethernet/WiFi)     │        │
│  └───────────────┘         └──────────────────────┘        │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ ESP Encrypted Packets
                            │ (IP Protocol 50)
                            ▼
                    ┌──────────────┐
                    │   Network    │
                    └──────────────┘
```

## What's Implemented

✅ **Core Functionality**
- IKEv2 tunnel creation
- ESP tunnel mode encryption
- AES-256 + SHA-384 crypto suite
- PSK authentication
- Connection management (connect/disconnect)
- Status monitoring
- Auto-connect via scheduled tasks

✅ **Certificate Support**
- CA certificate generation
- Device certificate generation
- PFX creation for Windows
- Certificate installation scripts

✅ **Testing & Verification**
- Test scripts for tunnel creation
- Verification commands
- Connectivity testing

## What's Missing (TODO)

⚠️ **Not Yet Implemented**
- ESP transport mode
- AH (Authentication Header) mode
- Combined ESP + AH mode
- Full certificate-based authentication
- IKEv1 support (only IKEv2)
- Traffic selectors (split tunneling)
- DPD (Dead Peer Detection)
- NAT traversal optimization

## Integration with Central Management

The IKEv2 manager can be integrated with the central management server:

```python
# In agents/windows/src/main.py
from ipsec_ikev2_manager import IKEv2Manager

ikev2_mgr = IKEv2Manager()

# Fetch tunnel config from server
tunnel_config = api_client.get_tunnel_config()

# Create tunnel
ikev2_mgr.create_ipsec_tunnel(
    connection_name=tunnel_config['name'],
    remote_gateway=tunnel_config['remote_gateway'],
    psk=tunnel_config['psk'],
    encryption=tunnel_config['encryption'],
    integrity=tunnel_config['integrity'],
    dh_group=tunnel_config['dh_group']
)

# Monitor and report status
status = ikev2_mgr.get_connection_status(tunnel_config['name'])
api_client.report_tunnel_status(status)
```

## Performance Expectations

| Metric | Without IPsec | With IPsec (AES-256) | Overhead |
|--------|--------------|----------------------|----------|
| Latency | 1-2 ms | 2-4 ms | +1-2 ms |
| Throughput | 1 Gbps | 800-900 Mbps | -10-20% |
| CPU Usage | 5% | 10-15% | +5-10% |

## Next Steps

1. **Configure Linux strongSwan peer** - See `agents/linux/README.md`
2. **Configure MacOS peer** - See `agents/macos/README.md`  
3. **Test multi-peer connectivity** - All 4 devices encrypted
4. **Capture Wireshark traces** - Prove ESP encryption
5. **Measure performance** - Latency and bandwidth tests
6. **Document for hackathon** - Technical docs, demo video

## References

- [Windows IKEv2 Documentation](https://learn.microsoft.com/en-us/windows-server/remote/remote-access/vpn/always-on-vpn/)
- [PowerShell VPN Cmdlets](https://learn.microsoft.com/en-us/powershell/module/vpnclient/)
- [IPsec RFC 4301](https://datatracker.ietf.org/doc/html/rfc4301)
- [IKEv2 RFC 7296](https://datatracker.ietf.org/doc/html/rfc7296)
