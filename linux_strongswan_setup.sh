#!/bin/bash
# strongSwan IPsec Setup for Linux Peer (10.221.108.85)
# Run this script on the Linux machine to configure IPsec tunnel with Windows

echo "=========================================="
echo "strongSwan IPsec Setup for Linux"
echo "=========================================="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "ERROR: Please run as root (sudo)"
    exit 1
fi

echo "Step 1: Installing strongSwan..."
apt-get update
apt-get install -y strongswan strongswan-pki libcharon-extra-plugins

echo ""
echo "Step 2: Backing up existing configuration..."
if [ -f /etc/ipsec.conf ]; then
    cp /etc/ipsec.conf /etc/ipsec.conf.backup.$(date +%Y%m%d_%H%M%S)
fi
if [ -f /etc/ipsec.secrets ]; then
    cp /etc/ipsec.secrets /etc/ipsec.secrets.backup.$(date +%Y%m%d_%H%M%S)
fi

echo ""
echo "Step 3: Creating /etc/ipsec.conf..."
cat > /etc/ipsec.conf << 'EOF'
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

echo ""
echo "Step 4: Creating /etc/ipsec.secrets..."
cat > /etc/ipsec.secrets << 'EOF'
# IPsec Pre-Shared Key
# Format: local-ip remote-ip : PSK "key"

10.221.108.85 10.221.108.81 : PSK "unified-ipsec-psk-2025-secure"
EOF

# Secure the secrets file
chmod 600 /etc/ipsec.secrets

echo ""
echo "Step 5: Restarting strongSwan..."
ipsec stop
sleep 2
ipsec start

echo ""
echo "Step 6: Checking IPsec status..."
sleep 3
ipsec status

echo ""
echo "=========================================="
echo "VERIFICATION COMMANDS"
echo "=========================================="
echo ""
echo "1. Check IPsec status:"
echo "   sudo ipsec status"
echo "   sudo ipsec statusall"
echo ""
echo "2. View Security Associations:"
echo "   sudo ipsec statusall | grep ESTABLISHED"
echo ""
echo "3. Test connectivity (will trigger IPsec):"
echo "   ping 10.221.108.81"
echo ""
echo "4. Monitor logs:"
echo "   sudo tail -f /var/log/syslog | grep charon"
echo ""
echo "5. Restart if needed:"
echo "   sudo ipsec restart"
echo ""
echo "=========================================="
echo "NEXT STEPS"
echo "=========================================="
echo ""
echo "1. From Linux: ping 10.221.108.81"
echo "2. From Windows: ping 10.221.108.85"
echo "3. Check Windows SAs: netsh advfirewall monitor show mmsa all"
echo "4. Check Linux SAs: sudo ipsec statusall"
echo "5. Capture with Wireshark: filter 'esp or isakmp'"
echo ""
