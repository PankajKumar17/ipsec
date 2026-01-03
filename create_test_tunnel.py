#!/usr/bin/env python3
"""
Create a test tunnel directly in the database (admin tool).
"""

import sys
import os

# Add parent dir to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'central-management'))

from database import db
from models.tunnel import Tunnel
from models.device import Device
from app import app

def create_test_tunnel():
    """Create a test tunnel."""
    with app.app_context():
        # Get first device
        device = Device.query.first()
        if not device:
            print("❌ No devices found. Register a device first.")
            return 1
        
        print(f"✓ Found device: {device.name} ({device.id})")
        
        # Check if tunnel already exists
        existing = Tunnel.query.filter_by(name="Test Site-to-Site Tunnel").first()
        if existing:
            print(f"⚠️  Tunnel already exists: {existing.name} ({existing.id})")
            print(f"   Status: {existing.ike_state}")
            return 0
        
        # Create tunnel
        tunnel = Tunnel(
            name="Test Site-to-Site Tunnel",
            device_id=device.id,
            local_address=device.ip_address or "192.168.1.100",
            local_subnet="192.168.1.0/24",
            remote_gateway="203.0.113.10",
            remote_subnet="10.0.0.0/24",
            remote_id="remote-office",
            auto_start=True,
            config={
                "psk": "MySecretPreSharedKey123!",
                "encryption": "aes256",
                "integrity": "sha256",
                "dh_group": "modp2048",
                "lifetime": 3600
            }
        )
        
        db.session.add(tunnel)
        db.session.commit()
        
        print(f"\n✅ Tunnel created successfully!")
        print(f"   ID: {tunnel.id}")
        print(f"   Name: {tunnel.name}")
        print(f"   Local: {tunnel.local_address} ({tunnel.local_subnet})")
        print(f"   Remote: {tunnel.remote_gateway} ({tunnel.remote_subnet})")
        print(f"\n📝 Tunnel config stored in database.")
        print(f"   Agent will sync and establish connection on next poll.")
        
        return 0

if __name__ == '__main__':
    sys.exit(create_test_tunnel())
