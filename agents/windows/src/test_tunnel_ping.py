"""
Test tunnel with actual ping packets

Sends ICMP echo requests through the tunnel to verify bidirectional flow.
"""

import os
import sys
import time
import struct
import socket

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
PEER_ADDRESS = "192.168.223.206"  # Remote peer
PEER_PORT = 5500

# Virtual IPs
LOCAL_VIRTUAL_IP = "10.255.0.5"
PEER_VIRTUAL_IP = "10.255.0.6"

def create_icmp_echo_request(seq=1):
    """Create an ICMP echo request packet."""
    # ICMP header: type (8), code (0), checksum (0 for now), id, sequence
    icmp_type = 8  # Echo request
    icmp_code = 0
    icmp_checksum = 0
    icmp_id = os.getpid() & 0xFFFF
    icmp_seq = seq
    
    # Pack ICMP header
    icmp_header = struct.pack('!BBHHH', icmp_type, icmp_code, icmp_checksum, icmp_id, icmp_seq)
    
    # Data payload
    data = b'Python tunnel test ping!'
    
    # Calculate checksum
    packet = icmp_header + data
    checksum = calculate_checksum(packet)
    
    # Repack with correct checksum
    icmp_header = struct.pack('!BBHHH', icmp_type, icmp_code, checksum, icmp_id, icmp_seq)
    
    return icmp_header + data

def calculate_checksum(data):
    """Calculate IP checksum."""
    if len(data) % 2 == 1:
        data += b'\x00'
    
    s = sum(struct.unpack('!%sH' % (len(data) // 2), data))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    
    return ~s & 0xFFFF

def create_ip_packet(src_ip, dst_ip, icmp_data):
    """Create an IP packet with ICMP payload."""
    # IP header fields
    version = 4
    ihl = 5  # Header length in 32-bit words
    tos = 0
    total_length = 20 + len(icmp_data)  # IP header + ICMP
    identification = os.getpid() & 0xFFFF
    flags = 0
    fragment_offset = 0
    ttl = 64
    protocol = 1  # ICMP
    checksum = 0  # Will calculate later
    
    # Convert IP addresses
    src = socket.inet_aton(src_ip)
    dst = socket.inet_aton(dst_ip)
    
    # Pack IP header (without checksum)
    version_ihl = (version << 4) + ihl
    flags_fragment = (flags << 13) + fragment_offset
    
    ip_header = struct.pack('!BBHHHBBH4s4s',
        version_ihl, tos, total_length,
        identification, flags_fragment,
        ttl, protocol, checksum,
        src, dst
    )
    
    # Calculate checksum
    checksum = calculate_checksum(ip_header)
    
    # Repack with correct checksum
    ip_header = struct.pack('!BBHHHBBH4s4s',
        version_ihl, tos, total_length,
        identification, flags_fragment,
        ttl, protocol, socket.htons(checksum),
        src, dst
    )
    
    return ip_header + icmp_data

def main():
    """Main test function."""
    print("=" * 70)
    print(f"Testing tunnel with ICMP pings to {PEER_ADDRESS}:{PEER_PORT}")
    print("=" * 70)
    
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
    
    # Create tunnel config
    print(f"\n[4/4] Creating tunnel to {PEER_ADDRESS}...")
    tunnel = TunnelConfig(
        id="test-tunnel-ping",
        name=f"Ping Test to {PEER_ADDRESS}",
        type=ConnectionType.HOST_TO_HOST,
        local=LocalConfig(
            identifier="windows-client",
            auth_method=AuthMethod.PSK,
            psk="test-psk-key"
        ),
        peer=PeerConfig(
            address=PEER_ADDRESS,
            port=PEER_PORT,
            identifier="remote-server",
            auth_method=AuthMethod.PSK,
            psk="test-psk-key"
        ),
        ike_proposal=IKEProposal(
            encryption=EncryptionAlgorithm.AES_256,
            integrity=IntegrityAlgorithm.SHA256,
            dh_group=DHGroup.MODP2048
        ),
        esp_proposal=ESPProposal(
            encryption=EncryptionAlgorithm.AES_256,
            integrity=IntegrityAlgorithm.SHA256
        ),
        local_ts=[
            TrafficSelector(
                subnets=[NetworkSubnet(network="0.0.0.0/0", prefix_length=0)],
                protocol="any"
            )
        ],
        remote_ts=[
            TrafficSelector(
                subnets=[NetworkSubnet(network="0.0.0.0/0", prefix_length=0)],
                protocol="any"
            )
        ],
        enabled=True
    )
    
    result = tunnel_mgr.add_tunnel(tunnel)
    if not result['success']:
        print(f"ERROR: Failed to add tunnel: {result.get('error')}")
        return 1
    
    print(f"✓ Tunnel created: {tunnel.name}")
    print(f"  Tunnel ID: {tunnel.id}")
    print(f"  Peer: {PEER_ADDRESS}:{PEER_PORT}")
    
    # Give tunnel time to initialize
    time.sleep(2)
    
    # Send ping packets
    print("\n" + "=" * 70)
    print("Sending ICMP ping packets through tunnel...")
    print("=" * 70)
    
    for i in range(5):
        print(f"\n[Ping {i+1}/5] Creating ICMP echo request...")
        
        # Create ICMP packet
        icmp_data = create_icmp_echo_request(seq=i+1)
        
        # Create IP packet
        ip_packet = create_ip_packet(LOCAL_VIRTUAL_IP, PEER_VIRTUAL_IP, icmp_data)
        
        print(f"  IP packet size: {len(ip_packet)} bytes")
        print(f"  Source: {LOCAL_VIRTUAL_IP} -> Destination: {PEER_VIRTUAL_IP}")
        
        # Send packet to adapter
        if tunnel_mgr.wintun_adapter:
            success = tunnel_mgr.wintun_adapter.send_packet(ip_packet)
            if success:
                print(f"  ✓ Packet sent to virtual adapter")
            else:
                print(f"  ✗ Failed to send packet")
        
        time.sleep(1)
    
    # Show stats
    print("\n" + "=" * 70)
    print("Final Statistics:")
    print("=" * 70)
    
    if tunnel_mgr.packet_forwarder:
        stats = tunnel_mgr.packet_forwarder.get_tunnel_stats(tunnel.id)
        if stats:
            print(f"Tunnel: {tunnel.id}")
            print(f"  Peer: {stats['peer_address']}:{stats['peer_port']}")
            print(f"  Packets Sent: {stats['packets_sent']}")
            print(f"  Packets Received: {stats['packets_received']}")
            print(f"  Bytes Sent: {stats['bytes_sent']}")
            print(f"  Bytes Received: {stats['bytes_received']}")
        else:
            print("No forwarder stats available")
    
    # Keep alive
    print("\n" + "=" * 70)
    print("Monitoring tunnel... Press Ctrl+C to stop")
    print("=" * 70)
    
    try:
        while True:
            time.sleep(5)
            
            if tunnel_mgr.packet_forwarder:
                stats = tunnel_mgr.packet_forwarder.get_tunnel_stats(tunnel.id)
                if stats:
                    print(f"\r[{time.strftime('%H:%M:%S')}] "
                          f"TX: {stats['packets_sent']} pkts / {stats['bytes_sent']} bytes | "
                          f"RX: {stats['packets_received']} pkts / {stats['bytes_received']} bytes",
                          end='', flush=True)
    
    except KeyboardInterrupt:
        print("\n\nShutting down...")
        tunnel_mgr.remove_tunnel(tunnel.id)
        tunnel_mgr.shutdown()
        print("✓ Tunnel closed")
        return 0

if __name__ == "__main__":
    sys.exit(main())
