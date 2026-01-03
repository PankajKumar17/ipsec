#!/usr/bin/env python3
"""
Fix devices table enum mismatch between database and model.
The database has uppercase enum values (WINDOWS, LINUX, etc.)
but the Python model expects lowercase.
"""

import psycopg2

# Connect to database
conn = psycopg2.connect('postgresql://postgres:pineox5378@localhost:5432/ipsec_central')
cur = conn.cursor()

print('Checking devices table schema...')

# Get current os_type values
cur.execute("SELECT DISTINCT os_type FROM devices ORDER BY os_type")
current_values = [row[0] for row in cur.fetchall()]
print(f'Current os_type values: {current_values}')

# Get current status values
cur.execute("SELECT DISTINCT status FROM devices ORDER BY status")
status_values = [row[0] for row in cur.fetchall()]
print(f'Current status values: {status_values}')

# Update to match Python enum (lowercase)
print('\nUpdating enum values to lowercase...')

updates = [
    ("UPDATE devices SET os_type = 'windows' WHERE os_type = 'WINDOWS'", 'os_type=WINDOWS'),
    ("UPDATE devices SET os_type = 'linux' WHERE os_type = 'LINUX'", 'os_type=LINUX'),
    ("UPDATE devices SET os_type = 'linux_ubuntu' WHERE os_type = 'LINUX_UBUNTU'", 'os_type=LINUX_UBUNTU'),
    ("UPDATE devices SET os_type = 'macos' WHERE os_type = 'MACOS'", 'os_type=MACOS'),
    ("UPDATE devices SET status = 'online' WHERE status = 'ONLINE'", 'status=ONLINE'),
    ("UPDATE devices SET status = 'offline' WHERE status = 'OFFLINE'", 'status=OFFLINE'),
    ("UPDATE devices SET status = 'pending' WHERE status = 'PENDING'", 'status=PENDING'),
    ("UPDATE devices SET status = 'error' WHERE status = 'ERROR'", 'status=ERROR'),
    ("UPDATE devices SET status = 'offline' WHERE status IS NULL", 'status=NULL'),
    ("UPDATE devices SET is_active = true WHERE is_active IS NULL", 'is_active=NULL'),
]

for query, desc in updates:
    cur.execute(query)
    if cur.rowcount > 0:
        print(f'  Updated {cur.rowcount} rows for {desc}')

conn.commit()

# Verify
print('\nVerifying updates...')
cur.execute("SELECT id, name, os_type, status FROM devices LIMIT 10")
devices = cur.fetchall()
for d in devices:
    print(f'  {d[1]}: os_type={d[2]}, status={d[3]}')

print('\nEnum values updated successfully')
conn.close()
