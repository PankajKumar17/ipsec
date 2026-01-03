import sqlite3
import os

db_path = os.path.join('central-management', 'instance', 'ipsec_manager.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print("Tables:", [t[0] for t in tables])

# Check tunnels
cursor.execute("SELECT name, local_address, remote_gateway FROM tunnels LIMIT 5")
tunnels = cursor.fetchall()
print("\nCurrent tunnels:")
for t in tunnels:
    print(f"  {t[0]}: {t[1]} -> {t[2]}")

conn.close()
