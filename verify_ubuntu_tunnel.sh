#!/bin/bash
# Verify Ubuntu IPsec Tunnel Status
# Run on Ubuntu (10.221.108.85)

echo ""
echo "=========================================="
echo "UBUNTU IPSEC TUNNEL VERIFICATION"
echo "=========================================="
echo ""

echo "[1/4] Checking strongSwan daemon..."
systemctl status strongswan-starter --no-pager | head -5

echo ""
echo "[2/4] Checking loaded connections..."
sudo swanctl --list-conns

echo ""
echo "[3/4] Checking active Security Associations..."
sudo swanctl --list-sas

echo ""
echo "[4/4] Checking recent strongSwan logs..."
sudo journalctl -u strongswan -n 30 --no-pager | grep -E "ESTABLISHED|CHILD_SA|IKE_SA|negotiation"

echo ""
echo "=========================================="
echo "EXPECTED OUTPUT"
echo "=========================================="
echo ""
echo "✓ If tunnel is working, you should see:"
echo "  win-ikev2: #1, ESTABLISHED"
echo "  local  'linux' @ 10.221.108.85"
echo "  remote 'windows' @ 10.221.108.81"
echo "  AES_CBC-256/HMAC_SHA2_256_128/PRF_HMAC_SHA2_256/MODP_2048"
echo ""
echo "=========================================="
echo "CONNECTIVITY TEST"
echo "=========================================="
echo ""
echo "Testing encrypted ping to Windows..."
ping -c 4 10.221.108.81

echo ""
echo "✓ Verification complete!"
echo ""
