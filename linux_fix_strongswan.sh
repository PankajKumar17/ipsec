# Fix strongSwan connectivity issues on Linux

# === STEP 1: Stop strongSwan and clear policies ===
sudo ipsec stop
sudo ip xfrm policy flush
sudo ip xfrm state flush

# === STEP 2: Test connectivity ===
echo "Testing connectivity to Windows..."
ping -c 2 10.221.108.81
curl -I http://10.221.108.81:8443/

# === STEP 3: Clean old config ===
sudo rm -f /etc/ipsec.conf /etc/ipsec.secrets

# === STEP 4: Create CORRECT config ===
cat << 'EOF' | sudo tee /etc/ipsec.conf
config setup
    charondebug="ike 1, knl 1, cfg 1"
    uniqueids=yes

conn windows-to-linux
    type=tunnel
    left=10.221.108.85
    leftsubnet=10.221.108.85/32
    right=10.221.108.81
    rightsubnet=10.221.108.81/32
    keyexchange=ikev2
    ike=aes256-sha256-modp2048!
    esp=aes256-sha256!
    authby=secret
    auto=route
    dpdaction=restart
    dpddelay=30s
    ikelifetime=28800s
    lifetime=3600s
EOF

echo '10.221.108.85 10.221.108.81 : PSK "unified-ipsec-psk-2025-secure"' | sudo tee /etc/ipsec.secrets
sudo chmod 600 /etc/ipsec.secrets

# === STEP 5: Start strongSwan with new config ===
sudo ipsec start
sleep 3

# === STEP 6: Verify HTTP still works ===
echo ""
echo "Testing HTTP access to central management..."
curl -I http://10.221.108.81:8443/

# === STEP 7: Check IPsec status ===
echo ""
echo "IPsec Status:"
sudo ipsec status

echo ""
echo "IMPORTANT: Changed auto=start to auto=route"
echo "This means IPsec will only activate when Windows initiates, not block all traffic"
