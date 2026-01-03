#!/usr/bin/env python3
"""
Quick setup for two computers on same WiFi.
Creates tunnel as soon as second device registers.
"""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'central-management'))

from database import db
from models.tunnel import Tunnel
from models.device import Device
from app import app

def wait_for_second_device():
    """Wait for second device to register."""
    print("🔍 Waiting for second device to register...")
    print("   (Start agent on Computer B now)\n")
    
    with app.app_context():
        while True:
            devices = Device.query.filter_by(is_active=True).all()
            
            if len(devices) >= 2:
                print(f"\n✅ Found {len(devices)} devices!\n")
                for dev in devices:
                    print(f"   • {dev.name} ({dev.ip_address}) - {dev.os_type}")
                return devices
            
            if len(devices) == 1:
                print(f"   Found 1 device ({devices[0].name}), waiting for 2nd...", end='\r')
            
            time.sleep(3)

def create_tunnel(dev_a, dev_b):
    """Create bidirectional tunnel."""
    with app.app_context():
        psk = "WiFi-Tunnel-SecureKey-2025!"
        
        print(f"\n🔧 Creating tunnel:")
        print(f"   {dev_a.name} ({dev_a.ip_address})")
        print(f"   ↕")
        print(f"   {dev_b.name} ({dev_b.ip_address})")
        print(f"   PSK: {psk}\n")
        
        # Tunnel A→B
        tunnel1 = Tunnel(
            name=f"{dev_a.name} to {dev_b.name}",
            device_id=dev_a.id,
            local_address=dev_a.ip_address,
            local_subnet=f"{dev_a.ip_address}/32",  # Single host
            remote_gateway=dev_b.ip_address,
            remote_subnet=f"{dev_b.ip_address}/32",  # Single host
            remote_id=dev_b.hostname,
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
        
        # Tunnel B→A
        tunnel2 = Tunnel(
            name=f"{dev_b.name} to {dev_a.name}",
            device_id=dev_b.id,
            local_address=dev_b.ip_address,
            local_subnet=f"{dev_b.ip_address}/32",
            remote_gateway=dev_a.ip_address,
            remote_subnet=f"{dev_a.ip_address}/32",
            remote_id=dev_a.hostname,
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
        
        db.session.add(tunnel1)
        db.session.add(tunnel2)
        db.session.commit()
        
        print(f"✅ Tunnels created!")
        print(f"\n⏱  Agents will sync within 5 minutes")
        print(f"   Or restart both agents for immediate sync\n")
        print(f"🌐 View status: http://localhost:8443/#tunnels")

def main():
    print("🚀 Same WiFi - IPsec Tunnel Setup")
    print("=" * 60)
    print("\n📋 Instructions:")
    print("   1. On Computer B: Copy agents folder")
    print("   2. Edit agents/windows/config/config.yaml")
    print("      - Change server URL to Computer A's IP")
    print("   3. Run: python agents/windows/src/main.py")
    print("   4. Wait for this script to detect it\n")
    print("=" * 60 + "\n")
    
    devices = wait_for_second_device()
    
    if len(devices) >= 2:
        create_tunnel(devices[0], devices[1])
        return 0
    
    return 1

if __name__ == '__main__':
    sys.exit(main())
