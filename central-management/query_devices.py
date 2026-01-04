#!/usr/bin/env python3
"""
Quick script to query all devices from the database.
"""
import sys
sys.path.insert(0, '.')

from app import app
from database import db
from models.device import Device

with app.app_context():
    try:
        all_devices = Device.query.all()
        active_devices = Device.query.filter_by(is_active=True).all()
        
        print(f"\n{'='*80}")
        print(f"TOTAL DEVICES IN DATABASE: {len(all_devices)}")
        print(f"ACTIVE DEVICES: {len(active_devices)}")
        print(f"INACTIVE DEVICES: {len(all_devices) - len(active_devices)}")
        print(f"{'='*80}\n")
        
        print("ALL DEVICES:")
        print(f"{'ID':<40} {'Name':<20} {'Hostname':<20} {'IP':<15} {'Active':<8} {'Status':<10}")
        print("-" * 120)
        
        for device in all_devices:
            print(f"{device.id:<40} {device.name:<20} {device.hostname:<20} {device.ip_address:<15} {str(device.is_active):<8} {device.status.value:<10}")
        
        print(f"\n{'='*80}\n")
        
    except Exception as e:
        print(f"Error querying database: {e}")
        import traceback
        traceback.print_exc()
