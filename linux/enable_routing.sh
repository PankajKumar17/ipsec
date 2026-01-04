#!/bin/bash
# Enable IP Forwarding
sysctl -w net.ipv4.ip_forward=1

# Enable NAT (Masquerade) for VPN traffic
iptables -t nat -A POSTROUTING -s 10.10.10.0/24 -o wlo1 -j MASQUERADE

# Allow Traffic Forwarding
iptables -A FORWARD -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
iptables -A FORWARD -s 10.10.10.0/24 -j ACCEPT

# Fix MTU/Packet Size issues (Critical for loading websites)
iptables -t mangle -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu

echo "✅ Internet Routing & NAT Enabled!"
