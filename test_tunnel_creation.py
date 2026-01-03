#!/usr/bin/env python3
"""
Test script for tunnel creation and establishment.
"""

import requests
import json
import sys

SERVER_URL = "http://localhost:8443"

def get_first_device():
    """Get first device from server."""
    response = requests.get(f"{SERVER_URL}/api/v1/devices")
    response.raise_for_status()
    
    devices = response.json().get('devices', [])
    if not devices:
        print("ERROR: No devices found. Register a device first.")
        return None
    
    device = devices[0]
    print(f"✓ Found device: {device['name']} ({device['id']})")
    return device

def create_tunnel(device_id, local_ip):
    """Create a test tunnel."""
    tunnel_data = {
        "name": "Test Site-to-Site Tunnel",
        "device_id": device_id,
        "local_address": local_ip,
        "local_subnet": "192.168.1.0/24",
        "remote_gateway": "203.0.113.10",
        "remote_subnet": "10.0.0.0/24",
        "remote_id": "remote-office",
        "auto_start": True,
        "config": {
            "psk": "MySecretPreSharedKey123!",
            "encryption": "aes256",
            "integrity": "sha256",
            "dh_group": "modp2048",
            "lifetime": 3600
        }
    }
    
    # For testing, we'll skip JWT auth (endpoints are public)
    # In production, you'd need to get a JWT token first
    print("\n📝 Creating tunnel...")
    print(f"   Local: {local_ip} ({tunnel_data['local_subnet']})")
    print(f"   Remote: {tunnel_data['remote_gateway']} ({tunnel_data['remote_subnet']})")
    
    # Note: This endpoint requires JWT auth, so let's use a workaround
    # In production you'd authenticate first
    
    # For now, let's manually add the tunnel to the database
    print("\n⚠️  Note: CREATE endpoint requires admin JWT token")
    print("   Tunnel configuration ready:")
    print(json.dumps(tunnel_data, indent=2))
    
    return tunnel_data

def list_tunnels():
    """List all tunnels."""
    response = requests.get(f"{SERVER_URL}/api/v1/tunnels")
    response.raise_for_status()
    
    tunnels = response.json().get('tunnels', [])
    print(f"\n📊 Current tunnels: {len(tunnels)}")
    
    for tunnel in tunnels:
        print(f"   • {tunnel['name']}")
        print(f"     {tunnel['local_address']} <-> {tunnel['remote_gateway']}")
        print(f"     Status: {tunnel.get('ike_state', 'unknown')}")
    
    return tunnels

def main():
    """Main test function."""
    print("🚀 IPsec Tunnel Creation Test\n")
    print("=" * 60)
    
    # Check server health
    try:
        response = requests.get(f"{SERVER_URL}/health")
        response.raise_for_status()
        print("✓ Server is healthy\n")
    except Exception as e:
        print(f"❌ Server not reachable: {e}")
        return 1
    
    # Get device
    device = get_first_device()
    if not device:
        return 1
    
    # Get device IP
    local_ip = device.get('ip_address') or device.get('ip_addresses', ['192.168.1.100'])[0]
    
    # Create tunnel configuration
    tunnel_config = create_tunnel(device['id'], local_ip)
    
    # List existing tunnels
    print("\n" + "=" * 60)
    list_tunnels()
    
    print("\n" + "=" * 60)
    print("\n✨ Tunnel Establishment Workflow:")
    print("   1. Admin creates tunnel via API (requires JWT)")
    print("   2. Central server stores tunnel config in database")
    print("   3. Agent polls /api/v1/tunnels?device_id=<id>")
    print("   4. Agent receives tunnel config and establishes connection")
    print("   5. Agent reports tunnel stats back to server")
    print("   6. Dashboard shows live tunnel status")
    
    print("\n📚 To complete the workflow:")
    print("   • Get JWT token: POST /api/v1/auth/login")
    print("   • Create tunnel: POST /api/v1/tunnels (with JWT)")
    print("   • Agent will auto-sync within 5 minutes")
    print("   • Or restart agent to sync immediately")
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
