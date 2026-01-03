#!/usr/bin/env python3
"""
Setup script for creating bidirectional tunnel between two computers.
Run this after both agents are registered with the server.
"""

import sys
import os
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'central-management'))

from database import db
from models.tunnel import Tunnel
from models.device import Device
from app import app

SERVER_URL = "http://localhost:8443"

def get_registered_devices():
    """Get all registered devices."""
    with app.app_context():
        devices = Device.query.filter_by(is_active=True).all()
        return devices

def get_device_info(device):
    """Get device IP info."""
    ip = device.ip_address
    if not ip and device.ip_addresses:
        # Parse JSON array if stored as string
        import json
        try:
            ips = json.loads(device.ip_addresses) if isinstance(device.ip_addresses, str) else device.ip_addresses
            ip = ips[0] if ips else None
        except:
            pass
    return ip

def create_bidirectional_tunnel(device_a, device_b, subnet_a="192.168.1.0/24", subnet_b="192.168.2.0/24", psk="MySecureSharedKey123!"):
    """
    Create bidirectional tunnel between two devices.
    
    Args:
        device_a: First device
        device_b: Second device
        subnet_a: Local subnet for device A
        subnet_b: Local subnet for device B
        psk: Pre-shared key (must be same on both sides)
    """
    with app.app_context():
        ip_a = get_device_info(device_a)
        ip_b = get_device_info(device_b)
        
        if not ip_a or not ip_b:
            print("❌ Could not determine IP addresses for devices")
            return False
        
        print(f"\n🔧 Creating bidirectional tunnel:")
        print(f"   Device A: {device_a.name} ({ip_a}) - Subnet: {subnet_a}")
        print(f"   Device B: {device_b.name} ({ip_b}) - Subnet: {subnet_b}")
        print(f"   PSK: {psk}")
        
        # Create tunnel A→B (on device A)
        tunnel_a_to_b = Tunnel(
            name=f"{device_a.name} to {device_b.name}",
            device_id=device_a.id,
            local_address=ip_a,
            local_subnet=subnet_a,
            remote_gateway=ip_b,
            remote_subnet=subnet_b,
            remote_id=device_b.hostname,
            auto_start=True,
            config={
                "psk": psk,
                "encryption": "aes256",
                "integrity": "sha256",
                "dh_group": "modp2048",
                "lifetime": 3600,
                "ike_version": 2
            }
        )
        
        # Create tunnel B→A (on device B)
        tunnel_b_to_a = Tunnel(
            name=f"{device_b.name} to {device_a.name}",
            device_id=device_b.id,
            local_address=ip_b,
            local_subnet=subnet_b,
            remote_gateway=ip_a,
            remote_subnet=subnet_a,
            remote_id=device_a.hostname,
            auto_start=True,
            config={
                "psk": psk,  # Same PSK!
                "encryption": "aes256",
                "integrity": "sha256",
                "dh_group": "modp2048",
                "lifetime": 3600,
                "ike_version": 2
            }
        )
        
        db.session.add(tunnel_a_to_b)
        db.session.add(tunnel_b_to_a)
        db.session.commit()
        
        print(f"\n✅ Tunnels created!")
        print(f"   Tunnel 1: {tunnel_a_to_b.id}")
        print(f"   Tunnel 2: {tunnel_b_to_a.id}")
        print(f"\n📋 Next steps:")
        print(f"   1. Ensure both computers have agents running")
        print(f"   2. Wait up to 5 minutes for sync (or restart agents)")
        print(f"   3. Check tunnel status: GET /api/v1/tunnels")
        print(f"   4. View in UI: http://localhost:8443/#tunnels")
        
        return True

def interactive_setup():
    """Interactive tunnel setup."""
    print("🚀 IPsec Tunnel Setup - Two Computer Configuration")
    print("=" * 60)
    
    devices = get_registered_devices()
    
    if len(devices) < 2:
        print(f"\n❌ Need at least 2 devices registered. Found: {len(devices)}")
        print("\n📝 To register a second device:")
        print("   1. Install agent on second computer")
        print("   2. Configure agents/windows/config/config.yaml with server URL")
        print("   3. Run: python run_windows_agent_debug.py")
        print("   4. Agent will auto-register with server")
        return 1
    
    print(f"\n✓ Found {len(devices)} registered devices:\n")
    for i, dev in enumerate(devices):
        ip = get_device_info(dev)
        print(f"   [{i+1}] {dev.name}")
        print(f"       OS: {dev.os_type} {dev.os_version}")
        print(f"       IP: {ip}")
        print(f"       Status: {dev.status}")
        print()
    
    # For now, use first two devices
    device_a = devices[0]
    device_b = devices[1]
    
    print(f"Creating tunnel between:")
    print(f"   • {device_a.name}")
    print(f"   • {device_b.name}")
    
    # Get subnet info
    print(f"\n⚙️  Configuration:")
    subnet_a = input(f"   Local subnet for {device_a.name} [192.168.1.0/24]: ").strip() or "192.168.1.0/24"
    subnet_b = input(f"   Local subnet for {device_b.name} [192.168.2.0/24]: ").strip() or "192.168.2.0/24"
    psk = input(f"   Pre-shared key [MySecureSharedKey123!]: ").strip() or "MySecureSharedKey123!"
    
    print(f"\n🔐 Security:")
    print(f"   • Encryption: AES-256")
    print(f"   • Integrity: SHA-256")
    print(f"   • DH Group: MODP-2048")
    print(f"   • IKE Version: 2")
    
    confirm = input(f"\n✓ Create tunnels? [y/N]: ").strip().lower()
    if confirm != 'y':
        print("Cancelled.")
        return 0
    
    success = create_bidirectional_tunnel(device_a, device_b, subnet_a, subnet_b, psk)
    return 0 if success else 1

def main():
    """Main entry point."""
    return interactive_setup()

if __name__ == '__main__':
    sys.exit(main())
