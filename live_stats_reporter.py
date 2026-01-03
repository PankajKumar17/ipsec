#!/usr/bin/env python3
"""
Live Tunnel Statistics Reporter
Monitors actual UDP tunnel traffic and reports to dashboard
"""

import requests
import time
import socket
import struct
import threading

CENTRAL_SERVER = "http://192.168.223.95:8443"
DEVICE_1_IP = "192.168.223.95"
DEVICE_2_IP = "192.168.223.206"

# Global counters
packets_sent = 0
packets_received = 0
bytes_sent = 0
bytes_received = 0
last_packet_time = time.time()

def monitor_traffic(local_port=5500):
    """Monitor UDP traffic on the tunnel port"""
    global packets_received, bytes_received, last_packet_time
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('0.0.0.0', local_port))
        sock.settimeout(1.0)
        
        print(f"✓ Monitoring traffic on port {local_port}")
        
        while True:
            try:
                data, addr = sock.recvfrom(65536)
                packets_received += 1
                bytes_received += len(data)
                last_packet_time = time.time()
            except socket.timeout:
                continue
            except Exception as e:
                print(f"Monitor error: {e}")
                break
                
    except Exception as e:
        print(f"✗ Failed to start traffic monitor: {e}")

def simulate_traffic():
    """Simulate sending packets (if peer_endpoint is not running)"""
    global packets_sent, bytes_sent
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        tunnel_id = b'test-tunnel-id00'
        
        while True:
            try:
                # Send test packet
                payload = f"Test packet {packets_sent}".encode()
                header = struct.pack('!B16sI', 1, tunnel_id, len(payload))
                packet = header + payload
                
                sock.sendto(packet, (DEVICE_2_IP, 5500))
                packets_sent += 1
                bytes_sent += len(packet)
                
                time.sleep(2)  # Send every 2 seconds
            except Exception as e:
                print(f"Send error: {e}")
                time.sleep(5)
                
    except Exception as e:
        print(f"✗ Failed to start traffic simulator: {e}")

def get_tunnel_from_server():
    """Get existing tunnel from server"""
    try:
        response = requests.get(f"{CENTRAL_SERVER}/api/v1/tunnels")
        if response.status_code == 200:
            tunnels = response.json().get('tunnels', [])
            if tunnels:
                # Use first available tunnel
                tunnel = tunnels[0]
                print(f"✓ Using tunnel: {tunnel['name']} ({tunnel['id']})")
                return tunnel
        print("No tunnels found on server")
        return None
    except Exception as e:
        print(f"✗ Error fetching tunnels: {e}")
        return None

def report_stats_loop(tunnel_id):
    """Continuously report statistics to server"""
    global packets_sent, packets_received, bytes_sent, bytes_received
    
    print(f"\n✓ Starting statistics reporter for tunnel {tunnel_id}")
    print("="*70)
    
    while True:
        try:
            # Prepare stats
            total_packets = packets_sent + packets_received
            total_bytes = bytes_sent + bytes_received
            
            # Report to server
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
            
            status = "✓" if response.status_code == 200 else "✗"
            timestamp = time.strftime("%H:%M:%S")
            
            print(f"[{timestamp}] {status} Reported: {total_packets} packets, {total_bytes} bytes "
                  f"(TX: {packets_sent}/{bytes_sent}, RX: {packets_received}/{bytes_received})")
            
            if response.status_code != 200:
                print(f"    Error: {response.text}")
                
        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] ✗ Report failed: {e}")
        
        time.sleep(5)  # Report every 5 seconds

def main():
    print("="*70)
    print("Live Tunnel Statistics Reporter with Traffic Monitoring")
    print("="*70)
    print()
    
    # Get tunnel from server
    tunnel = get_tunnel_from_server()
    if not tunnel:
        print("\n✗ No tunnel available. Please create a tunnel first.")
        return 1
    
    # Start traffic monitor in background
    monitor_thread = threading.Thread(target=monitor_traffic, daemon=True)
    monitor_thread.start()
    
    # Optional: Start traffic simulator if you want to generate test traffic
    # simulator_thread = threading.Thread(target=simulate_traffic, daemon=True)
    # simulator_thread.start()
    
    # Give monitor a moment to start
    time.sleep(2)
    
    try:
        # Start reporting stats
        report_stats_loop(tunnel['id'])
    except KeyboardInterrupt:
        print("\n\nShutting down...")
        return 0

if __name__ == "__main__":
    exit(main())
