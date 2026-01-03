#!/usr/bin/env python3
"""
Test IPsec Tunnel Traffic
Sends test data through established tunnels and monitors traffic
"""

import socket
import time
import requests
import threading
import sys

CENTRAL_SERVER = "http://192.168.223.95:8443"
DEVICE_1_IP = "192.168.223.95"
DEVICE_2_IP = "192.168.223.126"
TEST_PORT = 5000


class TrafficMonitor:
    """Monitor tunnel traffic on central server"""
    
    def __init__(self):
        self.running = False
        self.thread = None
    
    def start(self):
        """Start monitoring"""
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop)
        self.thread.daemon = True
        self.thread.start()
        print("✓ Traffic monitoring started")
    
    def stop(self):
        """Stop monitoring"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
    
    def _monitor_loop(self):
        """Monitor loop"""
        while self.running:
            try:
                response = requests.get(
                    f"{CENTRAL_SERVER}/api/v1/tunnels",
                    timeout=5
                )
                
                if response.status_code == 200:
                    data = response.json()
                    tunnels = data.get('tunnels', [])
                    
                    print("\n" + "="*80)
                    print(f"TUNNEL STATUS - {time.strftime('%H:%M:%S')}")
                    print("="*80)
                    
                    for tunnel in tunnels:
                        print(f"\nTunnel: {tunnel['name']}")
                        print(f"  ID: {tunnel['id']}")
                        print(f"  State: {tunnel.get('ike_state', 'UNKNOWN')}")
                        print(f"  Local: {tunnel.get('local_address')}")
                        print(f"  Remote: {tunnel.get('remote_gateway')}")
                        print(f"  Bytes In: {tunnel.get('bytes_in', 0):,}")
                        print(f"  Bytes Out: {tunnel.get('bytes_out', 0):,}")
                        print(f"  Packets In: {tunnel.get('packets_in', 0):,}")
                        print(f"  Packets Out: {tunnel.get('packets_out', 0):,}")
                    
                    print("="*80)
                
            except Exception as e:
                print(f"Monitor error: {e}")
            
            time.sleep(10)


def send_tcp_data(target_ip, port, message, count=10):
    """Send TCP data through tunnel"""
    print(f"\nSending TCP data to {target_ip}:{port}")
    
    for i in range(count):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((target_ip, port))
            
            data = f"{message} - Packet {i+1}/{count}".encode()
            sock.sendall(data)
            
            response = sock.recv(1024)
            print(f"✓ Sent packet {i+1}/{count}, received: {response.decode()}")
            
            sock.close()
            time.sleep(1)
            
        except Exception as e:
            print(f"✗ Error sending packet {i+1}: {e}")
        
        time.sleep(0.5)


def send_udp_data(target_ip, port, message, count=10):
    """Send UDP data through tunnel"""
    print(f"\nSending UDP data to {target_ip}:{port}")
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5)
    
    for i in range(count):
        try:
            data = f"{message} - Packet {i+1}/{count}".encode()
            sock.sendto(data, (target_ip, port))
            
            try:
                response, addr = sock.recvfrom(1024)
                print(f"✓ Sent UDP packet {i+1}/{count}, received: {response.decode()}")
            except socket.timeout:
                print(f"✓ Sent UDP packet {i+1}/{count} (no response)")
                
        except Exception as e:
            print(f"✗ Error sending UDP packet {i+1}: {e}")
        
        time.sleep(0.5)
    
    sock.close()


def send_icmp_ping(target_ip, count=10):
    """Send ICMP ping through tunnel"""
    import subprocess
    import platform
    
    print(f"\nSending ICMP ping to {target_ip}")
    
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    command = ['ping', param, str(count), target_ip]
    
    try:
        result = subprocess.run(command, capture_output=True, text=True)
        print(result.stdout)
    except Exception as e:
        print(f"✗ Error sending ping: {e}")


def start_tcp_echo_server(port):
    """Start TCP echo server for testing"""
    def server_thread():
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('0.0.0.0', port))
        server.listen(5)
        server.settimeout(1)
        
        print(f"✓ TCP Echo Server listening on port {port}")
        
        while True:
            try:
                client, addr = server.accept()
                data = client.recv(1024)
                if data:
                    print(f"  Received from {addr}: {data.decode()}")
                    client.sendall(b"ACK: " + data)
                client.close()
            except socket.timeout:
                continue
            except Exception as e:
                break
    
    thread = threading.Thread(target=server_thread)
    thread.daemon = True
    thread.start()


def start_udp_echo_server(port):
    """Start UDP echo server for testing"""
    def server_thread():
        server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        server.bind(('0.0.0.0', port))
        server.settimeout(1)
        
        print(f"✓ UDP Echo Server listening on port {port}")
        
        while True:
            try:
                data, addr = server.recvfrom(1024)
                if data:
                    print(f"  Received from {addr}: {data.decode()}")
                    server.sendto(b"ACK: " + data, addr)
            except socket.timeout:
                continue
            except Exception as e:
                break
    
    thread = threading.Thread(target=server_thread)
    thread.daemon = True
    thread.start()


def main():
    print("IPsec Tunnel Traffic Test")
    print("="*80)
    
    # Start traffic monitor
    monitor = TrafficMonitor()
    monitor.start()
    
    print("\nChoose test scenario:")
    print("1. Run as SERVER (on 192.168.223.126)")
    print("2. Run as CLIENT (on 192.168.223.95)")
    print("3. Send ICMP ping only")
    
    choice = input("\nEnter choice (1-3): ").strip()
    
    if choice == "1":
        # Run as server
        print("\nStarting servers...")
        start_tcp_echo_server(TEST_PORT)
        start_udp_echo_server(TEST_PORT + 1)
        
        print("\n✓ Servers running. Press Ctrl+C to stop.")
        print(f"✓ TCP Echo Server: 0.0.0.0:{TEST_PORT}")
        print(f"✓ UDP Echo Server: 0.0.0.0:{TEST_PORT + 1}")
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\nShutting down servers...")
    
    elif choice == "2":
        # Run as client
        print("\nStarting traffic tests...")
        
        # ICMP ping
        send_icmp_ping(DEVICE_2_IP, count=5)
        
        time.sleep(2)
        
        # TCP traffic
        try:
            send_tcp_data(DEVICE_2_IP, TEST_PORT, "Test TCP Message", count=5)
        except Exception as e:
            print(f"TCP test failed: {e}")
        
        time.sleep(2)
        
        # UDP traffic
        try:
            send_udp_data(DEVICE_2_IP, TEST_PORT + 1, "Test UDP Message", count=5)
        except Exception as e:
            print(f"UDP test failed: {e}")
        
        print("\n✓ Traffic tests completed")
        time.sleep(5)
    
    elif choice == "3":
        # Ping only
        send_icmp_ping(DEVICE_2_IP, count=10)
    
    else:
        print("Invalid choice")
    
    monitor.stop()


if __name__ == "__main__":
    main()
