#!/bin/bash
# AUTOMATED DEPLOYMENT SCRIPT (Requirement 3.7)

echo "🚀 Starting IPsec VPN Server Deployment..."

# 1. Install StrongSwan
sudo apt update && sudo apt install -y strongswan strongswan-pki libcharon-extra-plugins

# 2. Copy Configuration
echo "📂 Deploying Configuration..."
sudo cp ../linux/swanctl.conf /etc/swanctl/swanctl.conf

# 3. Enable Routing
echo "🌐 Enabling Internet Routing..."
sudo bash ../linux/enable_routing.sh

# 4. Restart Service
echo "🔄 Restarting StrongSwan..."
sudo systemctl restart strongswan-starter

# 5. Verify
echo "✅ Deployment Complete. Current Status:"
sudo swanctl --list-sas
