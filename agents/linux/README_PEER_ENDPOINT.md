# Linux Peer Endpoint

Simple UDP tunnel peer endpoint for Linux systems.

## Overview

This peer endpoint listens on UDP port 5500 and echoes back any packets it receives. It's designed to work with the unified IPsec solution for testing tunnel connectivity.

## Features

- UDP echo server for tunnel testing
- Systemd service integration
- Signal handling for graceful shutdown
- Detailed packet logging
- Statistics tracking

## Requirements

- Python 3.6+
- Linux with systemd (Ubuntu 18.04+, CentOS 7+, Debian 9+, etc.)
- Root access (for service installation)

## Quick Start

### Option 1: Run Interactively (Testing)

```bash
# Run directly without installation
cd agents/linux
python3 src/peer_endpoint.py

# Or specify custom port
python3 src/peer_endpoint.py 5500
```

### Option 2: Install as System Service

```bash
# Make setup script executable
cd agents/linux
chmod +x setup_peer_endpoint.sh

# Install the service
sudo ./setup_peer_endpoint.sh install

# Start the service
sudo ./setup_peer_endpoint.sh start

# Enable on boot (optional)
sudo ./setup_peer_endpoint.sh enable

# Check status
sudo ./setup_peer_endpoint.sh status

# View logs
sudo ./setup_peer_endpoint.sh logs
```

## Service Management

The setup script provides convenient commands:

```bash
# Installation
sudo ./setup_peer_endpoint.sh install      # Install service
sudo ./setup_peer_endpoint.sh uninstall    # Remove service

# Service Control
sudo ./setup_peer_endpoint.sh start        # Start service
sudo ./setup_peer_endpoint.sh stop         # Stop service
sudo ./setup_peer_endpoint.sh restart      # Restart service
sudo ./setup_peer_endpoint.sh status       # Show status

# Auto-start Configuration
sudo ./setup_peer_endpoint.sh enable       # Enable on boot
sudo ./setup_peer_endpoint.sh disable      # Disable on boot

# Monitoring
sudo ./setup_peer_endpoint.sh logs         # Follow logs
./setup_peer_endpoint.sh run               # Run interactively

# Help
./setup_peer_endpoint.sh help              # Show help
```

## Manual systemctl Commands

If you prefer using systemctl directly:

```bash
# Start/stop service
sudo systemctl start ipsec-peer-endpoint
sudo systemctl stop ipsec-peer-endpoint
sudo systemctl restart ipsec-peer-endpoint

# Check status
sudo systemctl status ipsec-peer-endpoint

# Enable/disable on boot
sudo systemctl enable ipsec-peer-endpoint
sudo systemctl disable ipsec-peer-endpoint

# View logs
sudo journalctl -u ipsec-peer-endpoint -f
sudo journalctl -u ipsec-peer-endpoint --since today
```

## Network Configuration

### Firewall Rules

Allow UDP port 5500:

```bash
# UFW (Ubuntu/Debian)
sudo ufw allow 5500/udp

# firewalld (CentOS/RHEL/Fedora)
sudo firewall-cmd --add-port=5500/udp --permanent
sudo firewall-cmd --reload

# iptables
sudo iptables -A INPUT -p udp --dport 5500 -j ACCEPT
sudo iptables-save > /etc/iptables/rules.v4
```

### Check Listening Port

```bash
# Verify the service is listening
sudo ss -ulnp | grep 5500
sudo netstat -ulnp | grep 5500
```

## Testing Connection

From another machine, you can test connectivity:

```bash
# Install netcat if needed
sudo apt-get install netcat  # Ubuntu/Debian
sudo yum install nc           # CentOS/RHEL

# Send test packet (note: this is raw UDP, not the protocol format)
echo "test" | nc -u <linux-ip> 5500

# Or use the traffic generator from the Windows/Mac machine
python generate_multi_traffic.py
```

## Troubleshooting

### Service won't start

```bash
# Check logs for errors
sudo journalctl -u ipsec-peer-endpoint -n 50

# Check if port is already in use
sudo ss -ulnp | grep 5500

# Verify Python is installed
python3 --version

# Check file permissions
ls -la /opt/ipsec-agent/linux/src/peer_endpoint.py
```

### No packets received

```bash
# Check if service is running
sudo systemctl status ipsec-peer-endpoint

# Check firewall
sudo ufw status          # Ubuntu
sudo firewall-cmd --list-all  # CentOS

# Test local connectivity
nc -u localhost 5500

# Check network interface
ip addr show
```

### Permission denied errors

```bash
# Ensure the script is executable
sudo chmod +x /opt/ipsec-agent/linux/src/peer_endpoint.py

# Verify service file permissions
ls -la /etc/systemd/system/ipsec-peer-endpoint.service

# Reload systemd if service file was modified
sudo systemctl daemon-reload
```

## File Locations

- **Source Code**: `/opt/ipsec-agent/linux/src/peer_endpoint.py`
- **Service File**: `/etc/systemd/system/ipsec-peer-endpoint.service`
- **Logs**: `journalctl -u ipsec-peer-endpoint`

## Protocol

The peer endpoint uses a simple UDP protocol:

- **Header Format**: `!B16sI` (1 byte version, 16 bytes tunnel ID, 4 bytes length)
- **Protocol Version**: 1
- **Default Port**: 5500
- **Behavior**: Echo server (sends back exact packet received)

## Integration with Central Management

To add this Linux device to the central management server:

```bash
# Get your IP address
ip addr show | grep "inet "

# Add to database (from management server)
python add_linux_device.py <linux-ip-address> <device-name>
```

## Security Considerations

- The service runs as root (required for low port binding)
- Consider using a dedicated user with CAP_NET_BIND_SERVICE capability
- Enable firewall rules to restrict access to trusted networks
- Monitor logs for suspicious activity
- Use IPsec/encryption for production deployments

## Performance Tuning

For high-throughput scenarios:

```bash
# Increase UDP buffer sizes
sudo sysctl -w net.core.rmem_max=26214400
sudo sysctl -w net.core.wmem_max=26214400
sudo sysctl -w net.core.rmem_default=26214400
sudo sysctl -w net.core.wmem_default=26214400

# Make persistent
echo "net.core.rmem_max=26214400" | sudo tee -a /etc/sysctl.conf
echo "net.core.wmem_max=26214400" | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
```

## Uninstallation

```bash
# Stop and remove the service
sudo ./setup_peer_endpoint.sh uninstall

# Remove firewall rules if added
sudo ufw delete allow 5500/udp
```

## Support

For issues or questions:
- Check logs: `sudo journalctl -u ipsec-peer-endpoint -f`
- Review service status: `sudo systemctl status ipsec-peer-endpoint`
- Test manually: `./setup_peer_endpoint.sh run`
