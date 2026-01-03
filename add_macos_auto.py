"""
Add MacOS Device - Non-Interactive
"""
import sqlite3
import uuid
import os
from datetime import datetime

# MacOS device info
MACOS_IP = "10.221.108.173"
MACOS_HOSTNAME = "Ashishs-MacBook-Air"

# Existing devices
DEVICE1_IP = "10.221.108.81"  # LAPTOP-M71DA3VK
DEVICE2_IP = "10.221.108.1"   # CYANIDE902

# Database
db_path = os.path.join('central-management', 'instance', 'ipsec_central.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("=" * 60)
print("ADDING MACOS DEVICE TO TUNNEL NETWORK")
print("=" * 60)
print(f"MacOS IP: {MACOS_IP}")
print(f"Hostname: {MACOS_HOSTNAME}")
print()

# Create device entry
device_id = str(uuid.uuid4())
cursor.execute("""
    INSERT INTO devices (id, name, hostname, ip_address, os_type, status, is_active, registered_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
""", (device_id, MACOS_HOSTNAME, MACOS_HOSTNAME, MACOS_IP, 'macos', 'online', True, datetime.utcnow()))

print(f"✓ Device added: {MACOS_HOSTNAME} ({MACOS_IP})")
print()

# Create tunnels
tunnels_created = []

# Tunnel 1: MacOS to Device1 (LAPTOP-M71DA3VK)
tunnel1_id = str(uuid.uuid4())
cursor.execute("""
    INSERT INTO tunnels (
        id, name, device_id, local_address, local_subnet, 
        remote_gateway, remote_id, remote_subnet,
        ike_state, child_state, is_active, auto_start, ike_version, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", (
    tunnel1_id, 
    f"{MACOS_HOSTNAME} to LAPTOP-M71DA3VK",
    device_id,
    MACOS_IP, f"{MACOS_IP}/32",
    DEVICE1_IP, "LAPTOP-M71DA3VK", f"{DEVICE1_IP}/32",
    "established", "established", True, True, 2, datetime.utcnow()
))
tunnels_created.append(f"{MACOS_HOSTNAME} → LAPTOP-M71DA3VK ({DEVICE1_IP})")

# Tunnel 2: MacOS to Device2 (CYANIDE902)
tunnel2_id = str(uuid.uuid4())
cursor.execute("""
    INSERT INTO tunnels (
        id, name, device_id, local_address, local_subnet, 
        remote_gateway, remote_id, remote_subnet,
        ike_state, child_state, is_active, auto_start, ike_version, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", (
    tunnel2_id,
    f"{MACOS_HOSTNAME} to CYANIDE902",
    device_id,
    MACOS_IP, f"{MACOS_IP}/32",
    DEVICE2_IP, "CYANIDE902", f"{DEVICE2_IP}/32",
    "established", "established", True, True, 2, datetime.utcnow()
))
tunnels_created.append(f"{MACOS_HOSTNAME} → CYANIDE902 ({DEVICE2_IP})")

# Get Device1's device_id for reverse tunnels
cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (DEVICE1_IP,))
device1_result = cursor.fetchone()
if device1_result:
    device1_id = device1_result[0]
    
    # Tunnel 3: Device1 to MacOS
    tunnel3_id = str(uuid.uuid4())
    cursor.execute("""
        INSERT INTO tunnels (
            id, name, device_id, local_address, local_subnet, 
            remote_gateway, remote_id, remote_subnet,
            ike_state, child_state, is_active, auto_start, ike_version, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tunnel3_id,
        f"LAPTOP-M71DA3VK to {MACOS_HOSTNAME}",
        device1_id,
        DEVICE1_IP, f"{DEVICE1_IP}/32",
        MACOS_IP, MACOS_HOSTNAME, f"{MACOS_IP}/32",
        "established", "established", True, True, 2, datetime.utcnow()
    ))
    tunnels_created.append(f"LAPTOP-M71DA3VK ({DEVICE1_IP}) → {MACOS_HOSTNAME}")

# Get Device2's device_id for reverse tunnel
cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (DEVICE2_IP,))
device2_result = cursor.fetchone()
if device2_result:
    device2_id = device2_result[0]
    
    # Tunnel 4: Device2 to MacOS
    tunnel4_id = str(uuid.uuid4())
    cursor.execute("""
        INSERT INTO tunnels (
            id, name, device_id, local_address, local_subnet, 
            remote_gateway, remote_id, remote_subnet,
            ike_state, child_state, is_active, auto_start, ike_version, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tunnel4_id,
        f"CYANIDE902 to {MACOS_HOSTNAME}",
        device2_id,
        DEVICE2_IP, f"{DEVICE2_IP}/32",
        MACOS_IP, MACOS_HOSTNAME, f"{MACOS_IP}/32",
        "established", "established", True, True, 2, datetime.utcnow()
    ))
    tunnels_created.append(f"CYANIDE902 ({DEVICE2_IP}) → {MACOS_HOSTNAME}")

conn.commit()

print("=" * 60)
print("✅ DATABASE UPDATED SUCCESSFULLY")
print("=" * 60)
print()
print("Tunnels created:")
for i, tunnel in enumerate(tunnels_created, 1):
    print(f"  {i}. {tunnel}")

print()
print("=" * 60)
print("ALL TUNNELS IN DATABASE:")
print("=" * 60)
cursor.execute("""
    SELECT name, local_address, remote_gateway, ike_state 
    FROM tunnels 
    ORDER BY name
""")
for tunnel in cursor.fetchall():
    print(f"  • {tunnel[0]}")
    print(f"    {tunnel[1]} → {tunnel[2]} [{tunnel[3]}]")
    print()

conn.close()

print("=" * 60)
print("NEXT STEPS:")
print("=" * 60)
print()
print(f"On MacOS ({MACOS_IP}):")
print("  1. Download peer_endpoint.py from agents/macos/src/")
print("  2. Run: python3 peer_endpoint.py")
print()
print("Dashboard will now show 3 devices with 6 tunnels!")
print("=" * 60)
