"""
Simple Tunnel Peer Endpoint

Listens on UDP port 4500, decapsulates packets, and echoes them back.
This is a basic peer endpoint for testing tunnel connectivity.
"""

import socket
import struct
import time
import sys

# Protocol constants (must match packet_forwarder.py)
HEADER_FORMAT = '!B16sI'
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
PROTOCOL_VERSION = 1

def run_peer_endpoint(listen_port=5500, listen_address='0.0.0.0'):
    """
    Run a simple peer endpoint that echoes packets back.
    
    Args:
        listen_port: UDP port to listen on
        listen_address: Address to bind to
    """
    print("=" * 60)
    print(f"Tunnel Peer Endpoint Starting")
    print("=" * 60)
    print(f"Listening on: {listen_address}:{listen_port}")
    print(f"Protocol Version: {PROTOCOL_VERSION}")
    print("=" * 60)
    
    # Create UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((listen_address, listen_port))
    sock.settimeout(1.0)
    
    print("\n✓ Socket ready. Waiting for packets...")
    print("  (Press Ctrl+C to stop)\n")
    
    packet_count = 0
    bytes_received = 0
    bytes_sent = 0
    last_peer = None
    
    try:
        while True:
            try:
                # Receive packet
                data, addr = sock.recvfrom(65536)
                
                if len(data) < HEADER_SIZE:
                    print(f"⚠ Packet too small from {addr}: {len(data)} bytes")
                    continue
                
                # Parse header
                header = data[:HEADER_SIZE]
                payload = data[HEADER_SIZE:]
                
                version, tunnel_id_bytes, payload_len = struct.unpack(
                    HEADER_FORMAT,
                    header
                )
                
                # Verify protocol
                if version != PROTOCOL_VERSION:
                    print(f"⚠ Unknown protocol version {version} from {addr}")
                    continue
                
                if payload_len != len(payload):
                    print(f"⚠ Payload length mismatch from {addr}: "
                          f"header={payload_len}, actual={len(payload)}")
                    continue
                
                # Decode tunnel ID
                tunnel_id = tunnel_id_bytes.rstrip(b'\x00').decode('utf-8')
                
                # Update stats
                packet_count += 1
                bytes_received += len(data)
                
                # Track peer
                if last_peer != addr:
                    print(f"\n✓ Connected to peer: {addr[0]}:{addr[1]}")
                    last_peer = addr
                
                # Log packet
                timestamp = time.strftime('%H:%M:%S')
                print(f"[{timestamp}] Received packet #{packet_count} from {addr[0]}:{addr[1]}")
                print(f"  Tunnel ID: {tunnel_id}")
                print(f"  Payload: {len(payload)} bytes")
                
                # Echo packet back (re-encapsulate and send)
                response = data  # Echo exact same packet
                sock.sendto(response, addr)
                
                bytes_sent += len(response)
                
                print(f"  ✓ Echoed back {len(response)} bytes")
                print(f"  Total: RX={bytes_received} bytes, TX={bytes_sent} bytes\n")
            
            except socket.timeout:
                continue
            except Exception as e:
                print(f"✗ Error processing packet: {e}")
                import traceback
                traceback.print_exc()
    
    except KeyboardInterrupt:
        print("\n\n" + "=" * 60)
        print("Shutting down...")
        print("=" * 60)
        print(f"Total Statistics:")
        print(f"  Packets: {packet_count}")
        print(f"  Bytes Received: {bytes_received}")
        print(f"  Bytes Sent: {bytes_sent}")
        print("=" * 60)
    
    finally:
        sock.close()
        print("✓ Socket closed")

if __name__ == "__main__":
    # Parse command line arguments
    port = 5500
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    
    run_peer_endpoint(listen_port=port)
