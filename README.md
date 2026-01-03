# Unified Cross-Platform IPsec Solution

A comprehensive, enterprise-grade IPsec solution for securing network traffic across Windows, Linux, and macOS platforms.

## Overview

This solution provides centralized management of IPsec policies and automated deployment across diverse operating systems. It enables network administrators to:

- Deploy IPsec security policies from a central server
- Automatically configure IPsec on Windows, Linux, and macOS
- Monitor tunnel status and health in real-time
- Manage certificates and key exchange parameters
- Support all IPsec modes (ESP Tunnel, ESP Transport, AH Tunnel, AH Transport, ESP+AH)

## Features

### Core Features
- **Unified Configuration**: Single policy format translated to OS-specific configurations
- **Automatic Encryption**: All outgoing traffic encrypted based on policies
- **Cross-Platform Support**: Windows, Linux (Debian/Ubuntu/RHEL/BOSS), macOS
- **Multi-Tunnel Capacity**: Support for multiple simultaneous encrypted tunnels
- **Auto-Start and Recovery**: Automatic activation at boot and reconnection
- **Monitoring and Logs**: Detailed logs of tunnel status and traffic summaries

### Bonus Features
- **Tunnel Visualization**: Graphical representation of active tunnels
- **Real-Time Traffic Monitoring**: Bandwidth, latency, packet loss statistics
- **Event Logs and Alerts**: Notifications for tunnel downtime and security warnings
- **Configuration Dashboard**: Web interface for managing tunnels and policies

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Central Management Server                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   REST API  │  │  Dashboard  │  │    PKI      │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   Policies  │  │ Monitoring  │  │   Database  │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTPS/TLS
                              │
       ┌──────────────────────┼──────────────────────┐
       │                      │                      │
       ▼                      ▼                      ▼
┌─────────────┐        ┌─────────────┐        ┌─────────────┐
│   Windows   │        │    Linux    │        │    macOS    │
│    Agent    │        │    Agent    │        │    Agent    │
├─────────────┤        ├─────────────┤        ├─────────────┤
│ WFP/IPsec   │        │ StrongSwan/ │        │ Network     │
│ PowerShell  │        │ Libreswan   │        │ Extension   │
└─────────────┘        └─────────────┘        └─────────────┘
```

## Quick Start

### Prerequisites
- Python 3.9+
- Docker and Docker Compose (for containerized deployment)
- Node.js 18+ (for web dashboard)

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/your-org/unified-ipsec-solution.git
cd unified-ipsec-solution
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Start the central server**
```bash
# Using Docker
docker-compose up -d

# Or manually
cd central-management
pip install -r requirements.txt
python app.py
```

4. **Deploy agents**
```bash
# Linux
cd agents/linux
sudo ./install.sh

# Windows (PowerShell as Administrator)
cd agents\windows
.\install.ps1

# macOS
cd agents/macos
sudo ./install.sh
```

## Configuration

### Central Server Configuration
Edit `config/central-server-config.yaml`:

```yaml
server:
  host: 0.0.0.0
  port: 8443
  ssl: true

database:
  url: postgresql://user:pass@localhost/ipsec

pki:
  ca_cert: /etc/ipsec/ca-cert.pem
  ca_key: /etc/ipsec/ca-key.pem
```

### Policy Configuration
Create policies in `config/policy-templates/`:

```yaml
name: site-to-site-vpn
mode: tunnel
protocol: esp
encryption:
  algorithm: aes256
  integrity: sha256
authentication:
  method: certificate
  ike_version: 2
tunnels:
  - local_subnet: 10.0.1.0/24
    remote_subnet: 10.0.2.0/24
    remote_gateway: 192.168.1.1
```

## IPsec Modes Supported

| Mode | Description |
|------|-------------|
| ESP Tunnel | Encrypts entire IP packet, adds new IP header |
| ESP Transport | Encrypts only payload, preserves original IP header |
| AH Tunnel | Authentication only, entire packet in new IP header |
| AH Transport | Authentication only, original IP header preserved |
| ESP+AH | Combined encryption and authentication |

## Cryptographic Options

### Encryption Algorithms
- AES-128-CBC
- AES-256-CBC
- AES-128-GCM
- AES-256-GCM
- ChaCha20-Poly1305

### Integrity Algorithms
- SHA-1 (legacy support)
- SHA-256
- SHA-384
- SHA-512

### Key Exchange
- IKEv1
- IKEv2
- DH Groups: 14, 15, 16, 19, 20, 21

### Authentication Methods
- Pre-Shared Key (PSK)
- X.509 Certificates
- EAP

## API Reference

See [docs/api-reference.md](docs/api-reference.md) for full API documentation.

### Quick Examples

```bash
# Create a device
curl -X POST https://server:8443/api/v1/devices \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"name": "linux-server-01", "os": "linux"}'

# Apply a policy
curl -X POST https://server:8443/api/v1/policies/apply \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"policy_id": "site-to-site", "devices": ["device-uuid"]}'

# Get tunnel status
curl https://server:8443/api/v1/tunnels/status \
  -H "Authorization: Bearer $TOKEN"
```

## CLI Usage

```bash
# Initialize CLI
ipsec-cli init --server https://server:8443

# List devices
ipsec-cli device list

# Create policy
ipsec-cli policy create --file policy.yaml

# Apply policy to device
ipsec-cli policy apply --policy site-to-site --device linux-server-01

# Check tunnel status
ipsec-cli tunnel status

# View logs
ipsec-cli logs --device linux-server-01 --tail 100
```

## Testing

```bash
# Run all tests
./scripts/run-tests.sh

# Run specific test suite
pytest tests/unit/
pytest tests/integration/
```

## Deployment Options

### Docker Compose
```bash
docker-compose up -d
```

### Kubernetes
```bash
kubectl apply -f deployment/kubernetes/
```

### Ansible
```bash
cd deployment/ansible
ansible-playbook -i inventory.ini playbook.yml
```

## Security Considerations

- All agent-to-server communication uses TLS 1.3
- Certificates are stored in platform-specific secure storage
- Pre-shared keys are encrypted at rest
- Regular certificate rotation is supported
- CRL and OCSP for certificate validation

## License

MIT License - See [LICENSE](LICENSE) file.

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

## Support

For issues and feature requests, please use the GitHub issue tracker.
