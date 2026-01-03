#!/usr/bin/env python3
"""
Create tunnel between Mac and Windows Computer B.
Run this after both devices are registered.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'central-management'))

from database import db
from models.tunnel import Tunnel
from models.device import Device
from app import app

def create_mac_windows_tunnel():
    """Create tunnel between Mac and Windows."""
    
    with app.app_context():
        # List all devices
        devices = Device.query.filter_by(is_active=True).all()
        
        print("📱 Registered Devices:")
        print("-" * 50)
        for i, d in enumerate(devices):
            print(f"  [{i+1}] {d.name}")
            print(f"      OS: {d.os_type}")
            print(f"      IP: {d.ip_address}")
            print()
        
        if len(devices) < 2:
            print("❌ Need at least 2 devices registered!")
            print("   Make sure both Mac and Windows agents are running.")
            return
        
        # Find Mac and Windows devices
        mac_device = None
        win_device = None
        
        for d in devices:
            os_type = str(d.os_type).lower()
            if 'mac' in os_type or 'darwin' in os_type:
                mac_device = d
            elif 'windows' in os_type and d.hostname == 'CYANIDE902':
                win_device = d
        
        # If not found automatically, let user pick
        if not mac_device or not win_device:
            print("Please enter device numbers:")
            try:
                mac_idx = int(input("  Mac device number: ")) - 1
                win_idx = int(input("  Windows (Computer B) device number: ")) - 1
                mac_device = devices[mac_idx]
                win_device = devices[win_idx]
            except (ValueError, IndexError):
                print("Invalid selection!")
                return
        
        print(f"\n🔧 Creating tunnel:")
        print(f"   Mac: {mac_device.name} ({mac_device.ip_address})")
        print(f"   Windows: {win_device.name} ({win_device.ip_address})")
        
        psk = "Mac-Windows-SecureKey-2025!"
        
        # Check if tunnel already exists
        existing = Tunnel.query.filter(
            ((Tunnel.device_id == mac_device.id) & (Tunnel.remote_gateway == win_device.ip_address)) |
            ((Tunnel.device_id == win_device.id) & (Tunnel.remote_gateway == mac_device.ip_address))
        ).first()
        
        if existing:
            print(f"\n⚠️  Tunnel already exists: {existing.name}")
            confirm = input("Delete and recreate? [y/N]: ").strip().lower()
            if confirm != 'y':
                return
            # Delete existing tunnels between these devices
            Tunnel.query.filter(
                ((Tunnel.device_id == mac_device.id) & (Tunnel.remote_gateway == win_device.ip_address)) |
                ((Tunnel.device_id == win_device.id) & (Tunnel.remote_gateway == mac_device.ip_address))
            ).delete()
            db.session.commit()
        
        # Create Mac → Windows tunnel
        tunnel1 = Tunnel(
            name=f"{mac_device.name} to {win_device.name}",
            device_id=mac_device.id,
            local_address=mac_device.ip_address,
            local_subnet=f"{mac_device.ip_address}/32",
            remote_gateway=win_device.ip_address,
            remote_subnet=f"{win_device.ip_address}/32",
            remote_id=win_device.hostname,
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
        
        # Create Windows → Mac tunnel
        tunnel2 = Tunnel(
            name=f"{win_device.name} to {mac_device.name}",
            device_id=win_device.id,
            local_address=win_device.ip_address,
            local_subnet=f"{win_device.ip_address}/32",
            remote_gateway=mac_device.ip_address,
            remote_subnet=f"{mac_device.ip_address}/32",
            remote_id=mac_device.hostname,
            auto_start=True,
            config={
                "psk": psk,  # Same PSK on both sides!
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
        
        print(f"\n✅ Tunnels created!")
        print(f"   • {tunnel1.name}")
        print(f"   • {tunnel2.name}")
        print(f"\n🔑 PSK: {psk}")
        print(f"\n⏱  Both agents will sync within 5 minutes")
        print(f"   Or restart agents for immediate sync")
        print(f"\n🌐 View status: http://localhost:8443/#tunnels")

if __name__ == '__main__':
    create_mac_windows_tunnel()
