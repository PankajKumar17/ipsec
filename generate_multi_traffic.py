#!/usr/bin/env python3
"""
Multi-Target Continuous Tunnel Traffic Generator
Sends packets to ALL peer devices
"""

import socket
import struct
import time
import random
import sys
import requests
import threading

# Configuration
LOCAL_IP = "10.221.108.81"
PEERS = [
    {"ip": "10.221.108.1", "name": "CYANIDE902"},      # Windows Device 2
    {"ip": "10.221.108.173", "name": "MacOS"},          # MacOS Device
    {"ip": "10.221.108.85", "name": "Linux"},           # Linux Device
]
PEER_PORT = 5500
TUNNEL_ID = b'test-tunnel-id00'
PROTOCOL_VERSION = 1
CENTRAL_SERVER = "http://10.221.108.81:8443"

# Statistics per peer
peer_stats = {}
for peer in PEERS:
    peer_stats[peer['ip']] = {
        'packets_sent': 0,
        'packets_received': 0,
        'bytes_sent': 0,
        'bytes_received': 0,
        'errors': 0
    }

tunnel_id = None

def get_tunnel_id():
    """Get tunnel ID from central server"""
    try:
        response = requests.get(f"{CENTRAL_SERVER}/api/v1/tunnels", timeout=5)
        if response.status_code == 200:
            tunnels = response.json().get('tunnels', [])
            if tunnels:
                return tunnels[0]['id']
    except:
        pass
    return None

def report_stats_to_server():
    """Report aggregated statistics to central server"""
    global peer_stats, tunnel_id
    
    while True:
        try:
            time.sleep(5)
            
            if tunnel_id:
                # Aggregate stats from all peers
                total_sent = sum(s['packets_sent'] for s in peer_stats.values())
                total_recv = sum(s['packets_received'] for s in peer_stats.values())
                total_bytes_sent = sum(s['bytes_sent'] for s in peer_stats.values())
                total_bytes_recv = sum(s['bytes_received'] for s in peer_stats.values())
                
                response = requests.post(
                    f"{CENTRAL_SERVER}/api/v1/tunnels/{tunnel_id}/stats",
                    json={
                        "ike_state": "ESTABLISHED",
                        "child_state": "ESTABLISHED",
                        "bytes_in": total_bytes_recv,
                        "bytes_out": total_bytes_sent,
                        "packets_in": total_recv,
                        "packets_out": total_sent
                    },
                    timeout=2
                )
                if response.status_code == 200:
                    print(f"    → Dashboard updated: {total_sent} packets sent")
        except Exception as e:
            pass

def send_continuous_traffic():
    """Send packets continuously to all peers"""
    global peer_stats
    
    # Create UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((LOCAL_IP, 0))
    sock.settimeout(0.5)
    
    print("=" * 70)
    print("Multi-Target Tunnel Traffic Generator")
    print("=" * 70)
    print(f"Source: {LOCAL_IP}")
    print(f"Targets:")
    for peer in PEERS:
        print(f"  - {peer['name']}: {peer['ip']}:{PEER_PORT}")
    print("Press Ctrl+C to stop")
    print("=" * 70)
    
    # Get tunnel ID
    global tunnel_id
    tunnel_id = get_tunnel_id()
    if tunnel_id:
        print(f"✓ Connected to dashboard (Tunnel ID: {tunnel_id[:8]}...)")
    print("=" * 70)
    print()
    
    try:
        while True:
            for peer in PEERS:
                try:
                    # Create test payload
                    payload_size = random.randint(100, 500)
                    payload = b'X' * payload_size
                    
                    # Create packet header
                    header = struct.pack('!B16sI', PROTOCOL_VERSION, TUNNEL_ID, len(payload))
                    packet = header + payload
                    
                    # Send to peer
                    sock.sendto(packet, (peer['ip'], PEER_PORT))
                    peer_stats[peer['ip']]['packets_sent'] += 1
                    peer_stats[peer['ip']]['bytes_sent'] += len(packet)
                    
                    # Try to receive response
                    try:
                        data, addr = sock.recvfrom(65535)
                        if addr[0] == peer['ip']:
                            peer_stats[peer['ip']]['packets_received'] += 1
                            peer_stats[peer['ip']]['bytes_received'] += len(data)
                    except socket.timeout:
                        pass
                    
                except Exception as e:
                    peer_stats[peer['ip']]['errors'] += 1
            
            # Sleep between rounds
            time.sleep(2)
            
            # Print status every 5 seconds
            if peer_stats[PEERS[0]['ip']]['packets_sent'] % 3 == 0:
                print(f"[{time.strftime('%H:%M:%S')}] Status:")
                for peer in PEERS:
                    stats = peer_stats[peer['ip']]
                    sent = stats['packets_sent']
                    recv = stats['packets_received']
                    loss = 0 if sent == 0 else ((sent - recv) / sent * 100)
                    print(f"  {peer['name']}: Sent={sent} | Recv={recv} | Loss={loss:.1f}%")
                print()
    
    except KeyboardInterrupt:
        print("\n\n" + "=" * 70)
        print("Traffic Generator Stopped")
        print("=" * 70)
        for peer in PEERS:
            stats = peer_stats[peer['ip']]
            print(f"\n{peer['name']} ({peer['ip']}):")
            print(f"  Packets Sent: {stats['packets_sent']:,}")
            print(f"  Packets Received: {stats['packets_received']:,}")
            print(f"  Bytes Sent: {stats['bytes_sent']:,}")
            print(f"  Bytes Received: {stats['bytes_received']:,}")
            loss = 0 if stats['packets_sent'] == 0 else ((stats['packets_sent'] - stats['packets_received']) / stats['packets_sent'] * 100)
            print(f"  Packet Loss: {loss:.2f}%")
        print("=" * 70)
    
    finally:
        sock.close()

if __name__ == "__main__":
    # Start background stats reporter
    stats_thread = threading.Thread(target=report_stats_to_server, daemon=True)
    stats_thread.start()
    
    # Start traffic generation
    send_continuous_traffic()
