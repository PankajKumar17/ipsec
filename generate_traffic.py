#!/usr/bin/env python3
"""
Continuous Tunnel Traffic Generator
Sends packets continuously to demonstrate live tunnel traffic
"""

import socket
import struct
import time
import random
import sys
import requests
import threading

# Configuration
PEER_IP = "10.221.108.1"  # Device 2 IP (CYANIDE902)
PEER_PORT = 5500
LOCAL_IP = "10.221.108.81"  # Device 1 IP (LAPTOP-M71DA3VK)
TUNNEL_ID = b'test-tunnel-id00'
PROTOCOL_VERSION = 1
CENTRAL_SERVER = "http://10.221.108.81:8443"

# Statistics
packets_sent = 0
packets_received = 0
bytes_sent = 0
bytes_received = 0
errors = 0
tunnel_id = None

def get_tunnel_id():
    """Get tunnel ID from central server"""
    try:
        response = requests.get(f"{CENTRAL_SERVER}/api/v1/tunnels", timeout=5)
        if response.status_code == 200:
            tunnels = response.json().get('tunnels', [])
            if tunnels:
                return tunnels[0]['id']  # Use first tunnel
    except:
        pass
    return None

def report_stats_to_server():
    """Report statistics to central server periodically"""
    global packets_sent, packets_received, bytes_sent, bytes_received, tunnel_id
    
    while True:
        try:
            if tunnel_id:
                response = requests.post(
                    f"{CENTRAL_SERVER}/api/v1/tunnels/{tunnel_id}/stats",
                    json={
                        "ike_state": "ESTABLISHED",
                        "child_state": "ESTABLISHED",
                        "bytes_in": bytes_received,
                        "bytes_out": bytes_sent,
                        "packets_in": packets_received,
                        "packets_out": packets_sent
                    },
                    timeout=5
                )
                if response.status_code == 200:
                    print(f"    → Dashboard updated: {packets_sent} packets sent")
        except:
            pass
        time.sleep(5)  # Report every 5 seconds

def send_continuous_traffic():
    """Send continuous test traffic through the tunnel"""
    global packets_sent, packets_received, bytes_sent, bytes_received, errors, tunnel_id
    
    print("="*70)
    print("Continuous Tunnel Traffic Generator with Dashboard Reporting")
    print("="*70)
    print(f"Source: {LOCAL_IP}")
    print(f"Destination: {PEER_IP}:{PEER_PORT}")
    print(f"Press Ctrl+C to stop")
    print("="*70)
    
    # Get tunnel ID
    tunnel_id = get_tunnel_id()
    if tunnel_id:
        print(f"✓ Connected to dashboard (Tunnel ID: {tunnel_id[:8]}...)")
    else:
        print("⚠ Dashboard not available (stats won't be reported)")
    print("="*70)
    print()
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2.0)
    
    # Start stats reporter thread
    if tunnel_id:
        reporter = threading.Thread(target=report_stats_to_server, daemon=True)
        reporter.start()
    
    last_report = time.time()
    
    try:
        while True:
            try:
                # Create test payload with random data
                payload_size = random.randint(100, 500)
                payload = f"Packet #{packets_sent} - ".encode() + b'X' * payload_size
                
                # Create packet header (version + tunnel_id + length)
                header = struct.pack('!B16sI', PROTOCOL_VERSION, TUNNEL_ID, len(payload))
                packet = header + payload
                
                # Send packet
                sock.sendto(packet, (PEER_IP, PEER_PORT))
                packets_sent += 1
                bytes_sent += len(packet)
                
                # Wait for echo response
                try:
                    response, addr = sock.recvfrom(65536)
                    if response:
                        packets_received += 1
                        bytes_received += len(response)
                except socket.timeout:
                    errors += 1
                
                # Report statistics every 5 seconds
                now = time.time()
                if now - last_report >= 5.0:
                    packet_loss = (errors / packets_sent * 100) if packets_sent > 0 else 0
                    throughput = bytes_sent / (now - last_report) / 1024  # KB/s
                    
                    print(f"[{time.strftime('%H:%M:%S')}] "
                          f"Sent: {packets_sent} packets ({bytes_sent:,} bytes) | "
                          f"Received: {packets_received} | "
                          f"Loss: {packet_loss:.1f}% | "
                          f"Throughput: {throughput:.2f} KB/s")
                    
                    last_report = now
                
                # Send 2 packets per second
                time.sleep(0.5)
                
            except KeyboardInterrupt:
                raise
            except Exception as e:
                errors += 1
                if errors % 10 == 0:
                    print(f"Warning: {errors} errors occurred")
                time.sleep(1)
                
    except KeyboardInterrupt:
        print("\n")
        print("="*70)
        print("Traffic Generator Stopped")
        print("="*70)
        print(f"Total Packets Sent: {packets_sent}")
        print(f"Total Packets Received: {packets_received}")
        print(f"Total Bytes Sent: {bytes_sent:,}")
        print(f"Total Bytes Received: {bytes_received:,}")
        print(f"Packet Loss: {(errors / packets_sent * 100) if packets_sent > 0 else 0:.2f}%")
        print("="*70)
    finally:
        sock.close()

if __name__ == "__main__":
    # Allow override of peer IP from command line
    if len(sys.argv) > 1:
        PEER_IP = sys.argv[1]
        print(f"Using peer IP: {PEER_IP}")
    
    send_continuous_traffic()
