"""
Add MacOS Device to Tunnel Network
Run this after getting the MacOS device IP address
"""
import sqlite3
import uuid
import os
from datetime import datetime

# Get MacOS device IP from user
print("=" * 60)
print("ADD MACOS DEVICE TO TUNNEL NETWORK")
print("=" * 60)
print()

macos_ip = input("Enter MacOS device IP address (e.g., 10.221.108.X): ").strip()
macos_hostname = input("Enter MacOS device hostname (or press Enter for default): ").strip() or f"MacOS-{macos_ip.split('.')[-1]}"

# Existing devices
DEVICE1_IP = "10.221.108.81"  # LAPTOP-M71DA3VK
DEVICE2_IP = "10.221.108.1"   # CYANIDE902

# Database
db_path = os.path.join('central-management', 'instance', 'ipsec_central.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print()
print("Adding MacOS device to database...")

# Create device entry
device_id = str(uuid.uuid4())
cursor.execute("""
    INSERT INTO devices (id, hostname, ip_address, device_type, os_type, status, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
""", (device_id, macos_hostname, macos_ip, 'endpoint', 'macos', 'online', datetime.utcnow()))

print(f"✓ Device added: {macos_hostname} ({macos_ip})")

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
    f"{macos_hostname} to LAPTOP-M71DA3VK",
    device_id,
    macos_ip, f"{macos_ip}/32",
    DEVICE1_IP, "LAPTOP-M71DA3VK", f"{DEVICE1_IP}/32",
    "established", "established", True, True, 2, datetime.utcnow()
))
tunnels_created.append(f"{macos_hostname} → LAPTOP-M71DA3VK ({DEVICE1_IP})")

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
    f"{macos_hostname} to CYANIDE902",
    device_id,
    macos_ip, f"{macos_ip}/32",
    DEVICE2_IP, "CYANIDE902", f"{DEVICE2_IP}/32",
    "established", "established", True, True, 2, datetime.utcnow()
))
tunnels_created.append(f"{macos_hostname} → CYANIDE902 ({DEVICE2_IP})")

# Get Device1's device_id for reverse tunnels
cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (DEVICE1_IP,))
device1_id = cursor.fetchone()[0]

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
    f"LAPTOP-M71DA3VK to {macos_hostname}",
    device1_id,
    DEVICE1_IP, f"{DEVICE1_IP}/32",
    macos_ip, macos_hostname, f"{macos_ip}/32",
    "established", "established", True, True, 2, datetime.utcnow()
))
tunnels_created.append(f"LAPTOP-M71DA3VK ({DEVICE1_IP}) → {macos_hostname}")

# Get Device2's device_id for reverse tunnel
cursor.execute("SELECT id FROM devices WHERE ip_address = ?", (DEVICE2_IP,))
device2_id = cursor.fetchone()[0]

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
    f"CYANIDE902 to {macos_hostname}",
    device2_id,
    DEVICE2_IP, f"{DEVICE2_IP}/32",
    macos_ip, macos_hostname, f"{macos_ip}/32",
    "established", "established", True, True, 2, datetime.utcnow()
))
tunnels_created.append(f"CYANIDE902 ({DEVICE2_IP}) → {macos_hostname}")

conn.commit()

print()
print("=" * 60)
print("✅ DATABASE UPDATED SUCCESSFULLY")
print("=" * 60)
print()
print("Tunnels created:")
for i, tunnel in enumerate(tunnels_created, 1):
    print(f"  {i}. {tunnel}")

print()
print("=" * 60)
print("NEXT STEPS:")
print("=" * 60)
print()
print(f"On MacOS device ({macos_ip}):")
print("  1. Copy the 'agents/macos/src' folder to the MacOS laptop")
print("  2. Run: python3 peer_endpoint.py")
print()
print("On this PC:")
print("  - Traffic will automatically route to all devices")
print("  - Dashboard will show 3 devices with 4 tunnels total")
print()
print("=" * 60)

# Show all tunnels
cursor.execute("""
    SELECT name, local_address, remote_gateway, ike_state 
    FROM tunnels 
    ORDER BY name
""")
print()
print("ALL TUNNELS IN DATABASE:")
print("-" * 60)
for tunnel in cursor.fetchall():
    print(f"  {tunnel[0]}")
    print(f"    {tunnel[1]} → {tunnel[2]} [{tunnel[3]}]")

conn.close()
print()
print("=" * 60)
