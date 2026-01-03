"""
Test script to create a tunnel to a remote peer

Creates a tunnel configuration and tests packet forwarding.
"""

import os
import sys
import time
import logging

# Fix Windows console encoding for Unicode characters
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Configure logging to see all INFO messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from common.models import (
    TunnelConfig,
    ConnectionType,
    PeerConfig,
    LocalConfig,
    IKEProposal,
    ESPProposal,
    TrafficSelector,
    NetworkSubnet,
    AuthMethod,
    EncryptionAlgorithm,
    IntegrityAlgorithm,
    DHGroup
)
from wfp_manager import WFPManager
from policy_manager import WindowsPolicyManager
from tunnel_manager import WindowsTunnelManager

# Wintun DLL path
WINTUN_DLL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'wintun.dll'))

# Remote peer address
PEER_ADDRESS = "10.221.108.1"  # Remote peer
PEER_PORT = 5500

# Local configuration
LOCAL_IDENTIFIER = "windows-client"

def create_test_tunnel():
    """Create a test tunnel configuration."""
    
    # Create tunnel config
    tunnel = TunnelConfig(
        id="test-tunnel-001",
        name=f"Test Tunnel to {PEER_ADDRESS}",
        type=ConnectionType.HOST_TO_HOST,
        local=LocalConfig(
            identifier=LOCAL_IDENTIFIER,
            address="0.0.0.0",
            port=5500,
            nat_t_port=5500
        ),
        peer=PeerConfig(
            identifier=f"peer-{PEER_ADDRESS}",
            address=PEER_ADDRESS,
            port=5500,
            nat_t_port=PEER_PORT,
            auth_method=AuthMethod.PSK,
            psk="test-shared-secret-123"
        ),
        ike_proposal=IKEProposal(
            encryption=EncryptionAlgorithm.AES_256_GCM,
            integrity=IntegrityAlgorithm.SHA256,
            dh_group=DHGroup.DH19,
            lifetime=86400
        ),
        esp_proposal=ESPProposal(
            encryption=EncryptionAlgorithm.AES_256_GCM,
            integrity=IntegrityAlgorithm.SHA256,
            dh_group=DHGroup.DH19,
            lifetime=3600
        ),
        traffic_selectors=[
            TrafficSelector(
                local_subnets=[NetworkSubnet.from_cidr("0.0.0.0/0")],
                remote_subnets=[NetworkSubnet.from_cidr("0.0.0.0/0")],
                protocol="any"
            )
        ],
        enabled=True
    )
    
    return tunnel

def main():
    """Main test function."""
    print("=" * 60)
    print(f"Creating tunnel to {PEER_ADDRESS}:{PEER_PORT}")
    print("=" * 60)
    
    # Initialize managers
    print("\n[1/4] Initializing WFP manager...")
    wfp = WFPManager()
    wfp.initialize()
    
    print("[2/4] Initializing policy manager...")
    policy_mgr = WindowsPolicyManager(wfp)
    policy_mgr.initialize()
    
    print("[3/4] Initializing tunnel manager...")
    tunnel_mgr = WindowsTunnelManager(
        wfp_manager=wfp,
        policy_manager=policy_mgr,
        wintun_dll_path=WINTUN_DLL_PATH
    )
    
    if not tunnel_mgr.initialize():
        print("ERROR: Failed to initialize tunnel manager")
        return 1
    
    if tunnel_mgr._use_virtual_adapter:
        print("✓ Using virtual adapter mode (Wintun)")
    else:
        print("✓ Using WFP mode")
    
    # Create and add tunnel
    print(f"\n[4/4] Creating tunnel to {PEER_ADDRESS}...")
    tunnel = create_test_tunnel()
    
    if not tunnel_mgr.add_tunnel(tunnel):
        print("ERROR: Failed to add tunnel")
        return 1
    
    print(f"✓ Tunnel created: {tunnel.name}")
    print(f"  Tunnel ID: {tunnel.id}")
    print(f"  Peer: {PEER_ADDRESS}:{PEER_PORT}")
    
    # Show tunnel details
    if tunnel.id in tunnel_mgr._tunnel_virtual_ips:
        local_ip, peer_ip = tunnel_mgr._tunnel_virtual_ips[tunnel.id]
        print(f"  Virtual IPs: {local_ip} <-> {peer_ip}")
    
    # Show tunnel status
    print("\n" + "=" * 60)
    print("Tunnel Status:")
    print("=" * 60)
    
    tunnels = tunnel_mgr.list_tunnels()
    for t in tunnels:
        print(f"  {t['name']}")
        print(f"    Status: {t['status']}")
        print(f"    Peer: {t['peer']}")
        print(f"    Bytes In: {t['bytes_in']}")
        print(f"    Bytes Out: {t['bytes_out']}")
    
    # Show forwarder stats
    if tunnel_mgr.packet_forwarder:
        print("\n" + "=" * 60)
        print("Packet Forwarder Stats:")
        print("=" * 60)
        
        stats = tunnel_mgr.packet_forwarder.get_all_tunnel_stats()
        if not stats or not any(stats.values()):
            print("  (No forwarder stats yet - waiting for packets...)")
        else:
            for tid, fwd_stats in stats.items():
                if fwd_stats:
                    print(f"  Tunnel: {tid}")
                    print(f"    Peer: {fwd_stats['peer_address']}:{fwd_stats['peer_port']}")
                    print(f"    Local Port: {fwd_stats['local_port']}")
                    print(f"    Packets Sent: {fwd_stats['packets_sent']}")
                    print(f"    Packets Received: {fwd_stats['packets_received']}")
                    print(f"    Bytes Sent: {fwd_stats['bytes_sent']}")
                    print(f"    Bytes Received: {fwd_stats['bytes_received']}")
    else:
        print("\n⚠ Packet forwarder not initialized")
    
    print("\n" + "=" * 60)
    print("Tunnel is active. Press Ctrl+C to stop...")
    print("=" * 60)
    
    try:
        while True:
            time.sleep(5)
            
            # Show updated stats
            if tunnel_mgr.packet_forwarder:
                stats = tunnel_mgr.packet_forwarder.get_tunnel_stats(tunnel.id)
                if stats:
                    print(f"\r[{time.strftime('%H:%M:%S')}] "
                          f"Sent: {stats['packets_sent']} pkts / {stats['bytes_sent']} bytes | "
                          f"Recv: {stats['packets_received']} pkts / {stats['bytes_received']} bytes",
                          end='', flush=True)
    
    except KeyboardInterrupt:
        print("\n\nShutting down...")
        tunnel_mgr.remove_tunnel(tunnel.id)
        tunnel_mgr.shutdown()
        print("✓ Tunnel closed")
        return 0

if __name__ == "__main__":
    sys.exit(main())
