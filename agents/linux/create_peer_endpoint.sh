#!/bin/bash
# Script to create peer_endpoint.py with correct formatting on Linux

cat > src/peer_endpoint.py << 'ENDOFFILE'
"""
Simple Tunnel Peer Endpoint for Linux

Listens on UDP port 5500, decapsulates packets, and echoes them back.
This is a basic peer endpoint for testing tunnel connectivity.
"""

import socket
import struct
import time
import sys
import signal

# Protocol constants (must match packet_forwarder.py)
HEADER_FORMAT = '!B16sI'
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
PROTOCOL_VERSION = 1

# Global flag for graceful shutdown
running = True

def signal_handler(signum, frame):
    """Handle termination signals gracefully"""
    global running
    print("\n\nReceived signal, shutting down...")
    running = False

def run_peer_endpoint(listen_port=5500, listen_address='0.0.0.0'):
    """
    Run a simple peer endpoint that echoes packets back.
    
    Args:
        listen_port: UDP port to listen on
        listen_address: Address to bind to
    """
    print("=" * 60)
    print(f"Tunnel Peer Endpoint Starting (Linux)")
    print("=" * 60)
    print(f"Listening on: {listen_address}:{listen_port}")
    print(f"Protocol Version: {PROTOCOL_VERSION}")
    print("=" * 60)
    
    # Create UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    # Linux-specific: Set SO_REUSEPORT if available
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    except AttributeError:
        pass  # SO_REUSEPORT not available on this system
    
    sock.bind((listen_address, listen_port))
    sock.settimeout(1.0)
    
    print("\n✓ Socket ready. Waiting for packets...")
    print("  (Press Ctrl+C to stop)\n")
    
    packet_count = 0
    bytes_received = 0
    bytes_sent = 0
    last_peer = None
    
    try:
        while running:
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
                if running:  # Only print error if we're still running
                    print(f"✗ Error processing packet: {e}")
                    import traceback
                    traceback.print_exc()
    
    except KeyboardInterrupt:
        print("\n\n" + "=" * 60)
        print("Shutting down...")
        print("=" * 60)
    
    finally:
        print("=" * 60)
        print(f"Total Statistics:")
        print(f"  Packets: {packet_count}")
        print(f"  Bytes Received: {bytes_received}")
        print(f"  Bytes Sent: {bytes_sent}")
        print("=" * 60)
        sock.close()
        print("✓ Socket closed")

if __name__ == "__main__":
    # Set up signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Parse command line arguments
    port = 5500
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print(f"Error: Invalid port number '{sys.argv[1]}'")
            print(f"Usage: {sys.argv[0]} [port]")
            sys.exit(1)
    
    run_peer_endpoint(listen_port=port)
ENDOFFILE

chmod +x src/peer_endpoint.py
echo "✓ peer_endpoint.py created successfully!"
echo "Run with: python3 src/peer_endpoint.py"
