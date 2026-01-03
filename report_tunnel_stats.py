#!/usr/bin/env python3
"""
Report tunnel statistics to central management server
Run this alongside your tunnel to update the dashboard
"""

import requests
import time
import sys

CENTRAL_SERVER = "http://192.168.223.95:8443"
DEVICE_1_IP = "192.168.223.95"
DEVICE_2_IP = "192.168.223.206"

def get_or_create_devices():
    """Get or create devices in database"""
    print("Fetching devices from server...")
    
    try:
        response = requests.get(f"{CENTRAL_SERVER}/api/v1/devices")
        if response.status_code == 200:
            devices = response.json().get('devices', [])
            
            # Find our devices
            device1 = None
            device2 = None
            
            for dev in devices:
                if dev['ip_address'] == DEVICE_1_IP:
                    device1 = dev
                if dev['ip_address'] == DEVICE_2_IP:
                    device2 = dev
            
            if device1 and device2:
                print(f"✓ Found Device 1: {device1['name']} ({device1['id']})")
                print(f"✓ Found Device 2: {device2['name']} ({device2['id']})")
                return device1, device2
            
            print("Devices not found, creating...")
            
            # Create Device 1 if missing
            if not device1:
                response = requests.post(
                    f"{CENTRAL_SERVER}/api/v1/devices",
                    json={
                        "name": f"Device-95-Active",
                        "ip_address": DEVICE_1_IP,
                        "os_type": "windows"
                    }
                )
                if response.status_code in [200, 201]:
                    device1 = response.json()['device']
                    print(f"✓ Created Device 1: {device1['id']}")
            
            # Create Device 2 if missing
            if not device2:
                response = requests.post(
                    f"{CENTRAL_SERVER}/api/v1/devices",
                    json={
                        "name": f"Device-206-Active",
                        "ip_address": DEVICE_2_IP,
                        "os_type": "windows"
                    }
                )
                if response.status_code in [200, 201]:
                    device2 = response.json()['device']
                    print(f"✓ Created Device 2: {device2['id']}")
            
            return device1, device2
            
    except Exception as e:
        print(f"✗ Error: {e}")
        return None, None

def get_or_create_tunnel(device1_id, device2_id):
    """Get or create tunnel in database"""
    print("\nFetching tunnels from server...")
    
    try:
        response = requests.get(f"{CENTRAL_SERVER}/api/v1/tunnels")
        if response.status_code == 200:
            tunnels = response.json().get('tunnels', [])
            
            # Find our tunnel
            for tunnel in tunnels:
                if tunnel['device_id'] == device1_id:
                    print(f"✓ Found tunnel: {tunnel['name']} ({tunnel['id']})")
                    return tunnel
        
        # Create tunnel
        print("Creating tunnel...")
        response = requests.post(
            f"{CENTRAL_SERVER}/api/v1/tunnels",
            json={
                "name": f"Live-Tunnel-95-to-206",
                "device_id": device1_id,
                "local_address": DEVICE_1_IP,
                "remote_gateway": DEVICE_2_IP,
                "local_subnet": f"{DEVICE_1_IP}/32",
                "remote_subnet": f"{DEVICE_2_IP}/32",
                "mode": "ESP_TUNNEL",
                "encryption_algorithm": "aes256",
                "auto_start": True
            }
        )
        
        if response.status_code in [200, 201]:
            tunnel = response.json()['tunnel']
            print(f"✓ Created tunnel: {tunnel['id']}")
            return tunnel
        else:
            print(f"✗ Failed to create tunnel: {response.text}")
            return None
            
    except Exception as e:
        print(f"✗ Error: {e}")
        return None

def report_stats(tunnel_id, packets_sent, bytes_sent):
    """Report statistics to central server"""
    try:
        response = requests.post(
            f"{CENTRAL_SERVER}/api/v1/tunnels/{tunnel_id}/stats",
            json={
                "ike_state": "ESTABLISHED",
                "child_state": "ESTABLISHED",
                "bytes_in": bytes_sent,
                "bytes_out": bytes_sent,
                "packets_in": packets_sent,
                "packets_out": packets_sent
            },
            headers={"X-API-Key": "demo-key"}
        )
        return response.status_code == 200
    except:
        return False

def main():
    print("="*70)
    print("Tunnel Statistics Reporter")
    print("="*70)
    
    # Get or create devices
    device1, device2 = get_or_create_devices()
    if not device1 or not device2:
        print("\n✗ Failed to get devices")
        return 1
    
    # Get or create tunnel
    tunnel = get_or_create_tunnel(device1['id'], device2['id'])
    if not tunnel:
        print("\n✗ Failed to get tunnel")
        return 1
    
    print("\n" + "="*70)
    print("✓ Setup complete! Reporting statistics...")
    print("="*70)
    print(f"Tunnel ID: {tunnel['id']}")
    print(f"Dashboard: {CENTRAL_SERVER}")
    print("Press Ctrl+C to stop\n")
    
    # Simulate statistics (in real implementation, read from peer_endpoint.py)
    packets = 0
    bytes_total = 0
    
    try:
        while True:
            # Increment stats (simulated)
            packets += 1
            bytes_total += 36  # Average packet size
            
            # Report to server every 5 seconds
            if packets % 5 == 0:
                success = report_stats(tunnel['id'], packets, bytes_total)
                status = "✓" if success else "✗"
                print(f"[{time.strftime('%H:%M:%S')}] {status} Reported: "
                      f"{packets} packets, {bytes_total} bytes")
            
            time.sleep(1)
    
    except KeyboardInterrupt:
        print("\n\n✓ Stopped")
        return 0

if __name__ == "__main__":
    sys.exit(main())
