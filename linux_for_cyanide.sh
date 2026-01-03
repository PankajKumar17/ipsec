#!/bin/bash
# Linux strongSwan configuration for CYANIDE902 connection
# Run on Linux (10.221.108.85)

echo ""
echo "=========================================="
echo "LINUX TO CYANIDE902 IPSEC SETUP"
echo "=========================================="
echo ""

# Stop strongSwan
echo "Stopping strongSwan..."
sudo ipsec stop

# Clear existing XFRM policies
echo "Clearing XFRM policies..."
sudo ip xfrm policy flush
sudo ip xfrm state flush

# Configure ipsec.conf
echo "Creating /etc/ipsec.conf..."
sudo tee /etc/ipsec.conf > /dev/null <<'EOF'
config setup
    uniqueids=yes
    charondebug="ike 2, knl 2, cfg 2"

conn cyanide-to-linux
    type=tunnel
    left=10.221.108.85
    leftsubnet=10.221.108.85/32
    right=10.221.108.1
    rightsubnet=10.221.108.1/32
    keyexchange=ikev2
    ike=aes256-sha256-modp2048!
    esp=aes256-sha256!
    authby=secret
    auto=route
    dpdaction=restart
    dpddelay=30s
EOF

echo "✓ ipsec.conf created"

# Configure ipsec.secrets
echo "Creating /etc/ipsec.secrets..."
echo '10.221.108.85 10.221.108.1 : PSK "unified-ipsec-psk-2025-secure"' | sudo tee /etc/ipsec.secrets
sudo chmod 600 /etc/ipsec.secrets
echo "✓ ipsec.secrets created"

# Restart strongSwan
echo ""
echo "Starting strongSwan..."
sudo ipsec restart
sleep 3

# Check status
echo ""
echo "=========================================="
echo "STRONGSWAN STATUS"
echo "=========================================="
sudo ipsec statusall

echo ""
echo "=========================================="
echo "TESTING CONNECTIVITY"
echo "=========================================="
ping -c 4 10.221.108.1

echo ""
echo "✓ Linux configuration complete!"
echo ""
echo "On CYANIDE902, verify with:"
echo "  netsh advfirewall monitor show mmsa all"
echo "  netsh advfirewall monitor show qmsa all"
echo ""
