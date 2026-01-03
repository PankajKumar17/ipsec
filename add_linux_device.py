#!/usr/bin/env python3
"""
Add Linux Device to Database
Adds the Linux device and creates tunnels to/from it
"""

import sqlite3
import uuid
from datetime import datetime

DB_PATH = 'central-management/instance/ipsec_central.db'

def add_linux_device():
    """Add Linux device and create tunnels"""
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Device details
    linux_ip = "10.221.108.85"
    linux_name = "Linux-Peer"
    central_ip = "10.221.108.81"
    central_name = "LAPTOP-M71DA3VK"
    windows_peer_ip = "10.221.108.1"
    windows_peer_name = "CYANIDE902"
    macos_ip = "10.221.108.173"
    macos_name = "Ashishs-MacBook-Air"
    
    # Check if device already exists
    cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (linux_ip,))
    existing = cursor.fetchone()
    
    if existing:
        print(f"✓ Linux device already exists with ID: {existing[0]}")
        device_id = existing[0]
    else:
        # Add Linux device
        device_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO devices (id, name, hostname, ip_address, os_type, status, last_seen, registered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            device_id,
            linux_name,
            linux_name,
            linux_ip,
            'LINUX',
            'ONLINE',
            datetime.now().isoformat(),
            datetime.now().isoformat()
        ))
        print(f"✓ Added Linux device: {linux_name} ({linux_ip})")
    
    # Get device IDs
    cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (central_ip,))
    central_id = cursor.fetchone()[0]
    
    cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (windows_peer_ip,))
    windows_id = cursor.fetchone()[0]
    
    cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (macos_ip,))
    macos_id = cursor.fetchone()[0]
    
    # Create tunnels (star topology: only to/from central server)
    tunnels_to_create = [
        # Linux to Central
        {
            'name': f'{linux_name}-to-{central_name}',
            'device_id': device_id,
            'local_address': linux_ip,
            'remote_address': central_ip,
        },
        # Central to Linux
        {
            'name': f'{central_name}-to-{linux_name}',
            'device_id': central_id,
            'local_address': central_ip,
            'remote_address': linux_ip,
        }
    ]
    
    tunnels_added = 0
    for tunnel in tunnels_to_create:
        # Check if tunnel already exists
        cursor.execute("""
            SELECT id FROM tunnels 
            WHERE local_address = ? AND remote_gateway = ?
        """, (tunnel['local_address'], tunnel['remote_address']))
        
        if cursor.fetchone():
            print(f"  ⚠ Tunnel already exists: {tunnel['name']}")
            continue
        
        # Create tunnel
        tunnel_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO tunnels (
                id, name, device_id, local_address, remote_gateway,
                ike_state, child_state, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            tunnel_id,
            tunnel['name'],
            tunnel['device_id'],
            tunnel['local_address'],
            tunnel['remote_address'],
            'ESTABLISHED',
            'ESTABLISHED',
            datetime.now().isoformat()
        ))
        print(f"  ✓ Created tunnel: {tunnel['name']}")
        tunnels_added += 1
    
    conn.commit()
    conn.close()
    
    print("\n" + "=" * 60)
    print("Summary:")
    print(f"  Device: {linux_name} ({linux_ip})")
    print(f"  Tunnels created: {tunnels_added}")
    print("=" * 60)
    
    # Show all devices
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name, ip_address, os_type, status FROM devices ORDER BY name")
    devices = cursor.fetchall()
    
    print("\nAll Devices:")
    for dev in devices:
        print(f"  - {dev[0]:25s} {dev[1]:15s} {dev[2]:10s} {dev[3]}")
    
    # Show all tunnels
    cursor.execute("SELECT name, local_address, remote_gateway, ike_state FROM tunnels ORDER BY name")
    tunnels = cursor.fetchall()
    
    print(f"\nAll Tunnels ({len(tunnels)}):")
    for tun in tunnels:
        print(f"  - {tun[0]:50s} {tun[1]:15s} → {tun[2]:15s} [{tun[3]}]")
    
    conn.close()

if __name__ == "__main__":
    add_linux_device()
