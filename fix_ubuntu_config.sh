#!/bin/bash
# Update Ubuntu strongSwan Config for Correct IP
# Run on Ubuntu (192.168.137.108)

echo ""
echo "=========================================="
echo "UPDATING UBUNTU IPSEC CONFIG"
echo "=========================================="
echo ""
echo "Correct IPs:"
echo "  Ubuntu (local): 192.168.137.108"
echo "  Windows (remote): 10.221.108.81"
echo ""

# Stop strongSwan
echo "[1/5] Stopping strongSwan..."
sudo swanctl --terminate --ike win-ikev2 2>/dev/null
sudo systemctl stop strongswan-starter

# Update configuration
echo ""
echo "[2/5] Creating correct configuration..."
sudo tee /etc/swanctl/conf.d/win-ikev2.conf > /dev/null <<'EOF'
connections {
    win-ikev2 {
        version = 2
        local_addrs = 192.168.137.108
        remote_addrs = 10.221.108.81
        
        local {
            auth = psk
            id = linux
        }
        
        remote {
            auth = psk
            id = windows
        }
        
        children {
            win-ikev2 {
                local_ts = 0.0.0.0/0
                remote_ts = 0.0.0.0/0
                esp_proposals = aes256-sha256-modp2048
                mode = tunnel
            }
        }
        
        proposals = aes256-sha256-modp2048
    }
}

secrets {
    ike-psk {
        secret = "unified-ipsec-psk-2025-secure"
    }
}
EOF

echo "✓ Configuration updated"

# Start strongSwan
echo ""
echo "[3/5] Starting strongSwan..."
sudo systemctl start strongswan-starter
sleep 2

# Load configuration
echo ""
echo "[4/5] Loading configuration..."
sudo swanctl --load-all

# Check status
echo ""
echo "[5/5] Checking status..."
sudo swanctl --list-conns

echo ""
echo "=========================================="
echo "WAITING FOR WINDOWS CONNECTION"
echo "=========================================="
echo ""
echo "Ubuntu is now listening on 192.168.137.108"
echo "Waiting for Windows (10.221.108.81) to connect..."
echo ""
echo "Monitor logs with:"
echo "  sudo journalctl -u strongswan -f"
echo ""
echo "Check SAs with:"
echo "  sudo swanctl --list-sas"
echo ""
