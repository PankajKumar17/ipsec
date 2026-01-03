#!/bin/bash
# Quick Linux strongSwan Setup for 10.221.108.85
# Run on Linux machine

echo "=========================================="
echo "Linux strongSwan IPsec Setup"
echo "=========================================="
echo ""

# Test connectivity to Windows first
echo "Step 1: Testing connectivity to Windows (10.221.108.81)..."
ping -c 2 10.221.108.81

if [ $? -eq 0 ]; then
    echo "✓ Windows server is reachable!"
else
    echo "○ Cannot ping Windows - may be ICMP blocked (not critical)"
fi
echo ""

# Test HTTP connection to central management
echo "Step 2: Testing HTTP connection to central management..."
curl -I http://10.221.108.81:8443/ --connect-timeout 5

if [ $? -eq 0 ]; then
    echo "✓ Central management is accessible!"
else
    echo "○ Cannot reach central management"
fi
echo ""

echo "Step 3: Installing strongSwan..."
sudo apt-get update
sudo apt-get install -y strongswan strongswan-pki libcharon-extra-plugins

echo ""
echo "Step 4: Backing up existing configuration..."
sudo cp /etc/ipsec.conf /etc/ipsec.conf.backup.$(date +%Y%m%d_%H%M%S) 2>/dev/null || true
sudo cp /etc/ipsec.secrets /etc/ipsec.secrets.backup.$(date +%Y%m%d_%H%M%S) 2>/dev/null || true

echo ""
echo "Step 5: Creating /etc/ipsec.conf..."
sudo tee /etc/ipsec.conf > /dev/null <<'EOF'
# strongSwan IPsec Configuration
# Tunnel to Windows peer (10.221.108.81)

config setup
    charondebug="ike 2, knl 2, cfg 2, net 2, esp 2, dmn 2, mgr 2"
    strictcrlpolicy=no
    uniqueids=yes

conn windows-to-linux
    type=tunnel
    
    # Local (Linux) settings
    left=10.221.108.85
    leftsubnet=10.221.108.85/32
    
    # Remote (Windows) settings
    right=10.221.108.81
    rightsubnet=10.221.108.81/32
    
    # IKE settings (Phase 1)
    keyexchange=ikev2
    ike=aes256-sha256-modp2048!
    ikelifetime=28800s
    
    # ESP settings (Phase 2)
    esp=aes256-sha256!
    lifetime=3600s
    margintime=540s
    rekeyfuzz=100%
    keyingtries=%forever
    
    # Authentication
    authby=secret
    
    # Auto-start
    auto=start
    
    # DPD (Dead Peer Detection)
    dpdaction=restart
    dpddelay=30s
    dpdtimeout=120s
EOF

echo "✓ /etc/ipsec.conf created"
echo ""

echo "Step 6: Creating /etc/ipsec.secrets..."
sudo tee /etc/ipsec.secrets > /dev/null <<'EOF'
# IPsec Pre-Shared Key
10.221.108.85 10.221.108.81 : PSK "unified-ipsec-psk-2025-secure"
EOF

sudo chmod 600 /etc/ipsec.secrets
sudo chown root:root /etc/ipsec.conf /etc/ipsec.secrets
echo "✓ /etc/ipsec.secrets created and secured"
echo ""

echo "Step 7: Starting strongSwan..."
sudo ipsec stop 2>/dev/null
sleep 2
sudo ipsec start

echo ""
echo "Step 8: Waiting for IPsec negotiation..."
sleep 5

echo ""
echo "Step 9: Checking IPsec status..."
sudo ipsec status

echo ""
echo "=========================================="
echo "VERIFICATION"
echo "=========================================="
echo ""

echo "IPsec Status:"
sudo ipsec statusall | grep -E "ESTABLISHED|INSTALLED|Security Associations"

echo ""
echo "Testing connectivity to Windows:"
ping -c 4 10.221.108.81

echo ""
echo "=========================================="
echo "COMMANDS FOR VERIFICATION"
echo "=========================================="
echo ""
echo "Check status:       sudo ipsec statusall"
echo "Check logs:         sudo tail -f /var/log/syslog | grep charon"
echo "Restart strongSwan: sudo ipsec restart"
echo "Manually connect:   sudo ipsec up windows-to-linux"
echo ""
echo "From Windows, check SAs:"
echo "  netsh advfirewall monitor show qmsa all"
echo ""
