"""Test sending a properly formatted tunnel packet"""
import socket
import struct
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Protocol from packet_forwarder.py
HEADER_FORMAT = '!B16sI'
PROTOCOL_VERSION = 1

def send_test_packet(target_ip, target_port):
    """Send a properly formatted test packet."""
    
    # Create socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3)
    
    # Create test payload
    payload = b"HELLO FROM TEST"
    
    # Create header
    tunnel_id = b"test-tunnel-001\x00"  # 16 bytes
    header = struct.pack(
        HEADER_FORMAT,
        PROTOCOL_VERSION,
        tunnel_id,
        len(payload)
    )
    
    # Combine header + payload
    packet = header + payload
    
    print(f"Sending to {target_ip}:{target_port}")
    print(f"  Payload: {len(payload)} bytes")
    print(f"  Total packet: {len(packet)} bytes")
    
    # Send
    sock.sendto(packet, (target_ip, target_port))
    print("✓ Packet sent")
    
    # Wait for response
    try:
        data, addr = sock.recvfrom(65536)
        print(f"\n✓ Got response from {addr}")
        print(f"  Response size: {len(data)} bytes")
        
        # Parse response
        if len(data) >= struct.calcsize(HEADER_FORMAT):
            header = data[:struct.calcsize(HEADER_FORMAT)]
            resp_payload = data[struct.calcsize(HEADER_FORMAT):]
            
            version, tid_bytes, plen = struct.unpack(HEADER_FORMAT, header)
            tid = tid_bytes.rstrip(b'\x00').decode('utf-8')
            
            print(f"  Version: {version}")
            print(f"  Tunnel ID: {tid}")
            print(f"  Payload: {resp_payload}")
            print("\n✓ TEST PASSED - Peer endpoint is working!")
        
    except socket.timeout:
        print("\n✗ No response (timeout)")
        print("  Peer endpoint may not be running or firewall blocking")
    
    sock.close()

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 5500
    send_test_packet(target, port)
