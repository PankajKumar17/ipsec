import sqlite3
import os

db_path = os.path.join('central-management', 'instance', 'ipsec_central.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get devices table schema
cursor.execute("PRAGMA table_info(devices)")
print("DEVICES TABLE COLUMNS:")
for col in cursor.fetchall():
    print(f"  {col[1]} ({col[2]})")

print()

# Get tunnels table schema  
cursor.execute("PRAGMA table_info(tunnels)")
print("TUNNELS TABLE COLUMNS:")
for col in cursor.fetchall():
    print(f"  {col[1]} ({col[2]})")

conn.close()
