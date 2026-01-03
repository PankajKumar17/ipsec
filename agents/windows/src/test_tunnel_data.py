"""
Test Tunnel Data Flow

Simple test to verify packets flow through tunnels.
"""

import sys
import os

# Simpler path setup
sys.path.insert(0, os.path.dirname(__file__))

import time
import socket
import struct
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_packet_forwarding():
    """Test packet forwarding through tunnel forwarder."""
    print("\n=== Starting Tunnel Data Flow Test ===\n")
    
    # Import here to avoid issues
    from packet_forwarder import TunnelPacketForwarder
    
    # Initialize packet forwarder
    forwarder = TunnelPacketForwarder()
    print("✓ Initialized packet forwarder")
    
    # Start test peer server
    peer_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    peer_sock.bind(('127.0.0.1', 14500))
    peer_sock.settimeout(3.0)
    print("✓ Test peer listening on 127.0.0.1:14500")
    print("✓ Test peer listening on 127.0.0.1:14500")
    
    # Track received packets
    received_packets = []
    
    def handle_packet_from_peer(packet_data: bytes):
        """Handle packets received from peer."""
        print(f"✓ Callback received packet from peer: {len(packet_data)} bytes")
        received_packets.append(packet_data)
    
    forwarder.set_packet_to_adapter_callback(handle_packet_from_peer)
    print("✓ Set packet callback")
    
    # Add tunnel to forwarder
    tunnel_id = 'test-tunnel-001'
    if not forwarder.add_tunnel(
        tunnel_id,
        '127.0.0.1',
        14500,
        local_port=14501
    ):
        print("✗ Failed to add tunnel to forwarder")
        return False
    
    print(f"✓ Added tunnel: {tunnel_id}")
    time.sleep(0.5)  # Let receiver thread start
    
    # Create test packet
    test_payload = b"Hello from test tunnel!"
    print(f"\n→ Sending test packet: '{test_payload.decode()}'")
    
    # Forward packet to peer
    if not forwarder.forward_packet_to_peer(tunnel_id, test_payload):
        print("✗ Failed to forward test packet")
        forwarder.shutdown()
        peer_sock.close()
        return False
    
    print("✓ Packet forwarded to peer")
    
    # Try to receive at peer
    try:
        data, addr = peer_sock.recvfrom(65536)
        print(f"✓ Peer received packet from {addr}: {len(data)} bytes")
        
        # Verify encapsulation header
        HEADER_FORMAT = '!B16sI'
        HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
        
        if len(data) < HEADER_SIZE:
            print(f"✗ Received packet too small: {len(data)} bytes")
            forwarder.shutdown()
            peer_sock.close()
            return False
        
        header = data[:HEADER_SIZE]
        payload = data[HEADER_SIZE:]
        
        version, tunnel_id_bytes, payload_len = struct.unpack(HEADER_FORMAT, header)
        
        print(f"  Header: version={version}, payload_len={payload_len}")
        print(f"  Payload: '{payload.decode()}'")
        
        if payload == test_payload:
            print("✓ Payload matches original!")
        else:
            print("✗ Payload mismatch")
            forwarder.shutdown()
            peer_sock.close()
            return False
        
        # Send packet back to simulate peer response
        print(f"\n← Sending response back from peer")
        response_payload = b"Response from peer!"
        
        tunnel_id_bytes = tunnel_id.encode('utf-8').ljust(16, b'\x00')[:16]
        response_header = struct.pack(
            HEADER_FORMAT,
            1,  # version
            tunnel_id_bytes,
            len(response_payload)
        )
        
        peer_sock.sendto(response_header + response_payload, addr)
        print("✓ Response sent from peer")
        
        # Wait for callback
        time.sleep(1.5)
        
        if received_packets:
            print(f"✓ Received {len(received_packets)} packet(s) at forwarder callback")
            print(f"  First packet: '{received_packets[0].decode()}'")
        else:
            print("✗ No packets received at callback")
            forwarder.shutdown()
            peer_sock.close()
            return False
    
    except socket.timeout:
        print("✗ Timeout waiting for packet at peer")
        forwarder.shutdown()
        peer_sock.close()
        return False
    
    except Exception as e:
        print(f"✗ Error during test: {e}")
        import traceback
        traceback.print_exc()
        forwarder.shutdown()
        peer_sock.close()
        return False
    
    # Cleanup
    forwarder.shutdown()
    peer_sock.close()
    print("\n✓ Cleanup complete")
    
    # Print stats
    stats = forwarder.get_tunnel_stats(tunnel_id)
    if stats:
        print(f"\nTunnel stats:")
        print(f"  Packets sent: {stats['packets_sent']}")
        print(f"  Packets received: {stats['packets_received']}")
        print(f"  Bytes sent: {stats['bytes_sent']}")
        print(f"  Bytes received: {stats['bytes_received']}")
    
    print("\n=== Test Complete: SUCCESS ===\n")
    return True


if __name__ == '__main__':
    success = test_packet_forwarding()
    sys.exit(0 if success else 1)
