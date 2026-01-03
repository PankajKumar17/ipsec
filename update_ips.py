"""
Update tunnel IP addresses in database
"""
import sqlite3
import os

# Database path
db_path = os.path.join('central-management', 'instance', 'ipsec_central.db')

# New IP addresses
OLD_IP_1 = '192.168.223.95'
NEW_IP_1 = '10.221.108.81'

OLD_IP_2 = '192.168.223.206'
NEW_IP_2 = '10.221.108.1'

def update_database():
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("Updating tunnel IP addresses...")
    
    # Update tunnels table
    cursor.execute("""
        UPDATE tunnels 
        SET local_address = ?, local_subnet = ?
        WHERE local_address = ?
    """, (NEW_IP_1, f"{NEW_IP_1}/32", OLD_IP_1))
    print(f"Updated Device 1 local addresses: {OLD_IP_1} -> {NEW_IP_1}")
    
    cursor.execute("""
        UPDATE tunnels 
        SET remote_gateway = ?, remote_subnet = ?
        WHERE remote_gateway = ?
    """, (NEW_IP_1, f"{NEW_IP_1}/32", OLD_IP_1))
    print(f"Updated Device 1 remote addresses: {OLD_IP_1} -> {NEW_IP_1}")
    
    cursor.execute("""
        UPDATE tunnels 
        SET local_address = ?, local_subnet = ?
        WHERE local_address = ?
    """, (NEW_IP_2, f"{NEW_IP_2}/32", OLD_IP_2))
    print(f"Updated Device 2 local addresses: {OLD_IP_2} -> {NEW_IP_2}")
    
    cursor.execute("""
        UPDATE tunnels 
        SET remote_gateway = ?, remote_subnet = ?
        WHERE remote_gateway = ?
    """, (NEW_IP_2, f"{NEW_IP_2}/32", OLD_IP_2))
    print(f"Updated Device 2 remote addresses: {OLD_IP_2} -> {NEW_IP_2}")
    
    # Update devices table
    cursor.execute("""
        UPDATE devices 
        SET ip_address = ?
        WHERE ip_address = ?
    """, (NEW_IP_1, OLD_IP_1))
    print(f"Updated Device 1 in devices table")
    
    cursor.execute("""
        UPDATE devices 
        SET ip_address = ?
        WHERE ip_address = ?
    """, (NEW_IP_2, OLD_IP_2))
    print(f"Updated Device 2 in devices table")
    
    conn.commit()
    
    # Show updated tunnels
    cursor.execute("SELECT name, local_address, remote_gateway FROM tunnels")
    tunnels = cursor.fetchall()
    
    print("\n=== Updated Tunnels ===")
    for tunnel in tunnels:
        print(f"  {tunnel[0]}: {tunnel[1]} -> {tunnel[2]}")
    
    conn.close()
    print("\n✅ Database updated successfully!")

if __name__ == '__main__':
    update_database()
