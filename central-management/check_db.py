#!/usr/bin/env python3
"""Check PostgreSQL database connection and tables."""

import psycopg2

# Connect to database
conn = psycopg2.connect('postgresql://postgres:pineox5378@localhost:5432/ipsec_central')
cur = conn.cursor()

# Get all tables
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
tables = [row[0] for row in cur.fetchall()]
print('Tables in database:', tables)

# Check if devices table exists
if 'devices' in tables:
    cur.execute('SELECT COUNT(*) FROM devices')
    count = cur.fetchone()[0]
    print(f'\nDevices table exists with {count} rows')
    
    if count > 0:
        cur.execute('SELECT id, name, hostname, ip_address, os_type, status FROM devices LIMIT 5')
        devices = cur.fetchall()
        print('\nSample devices:')
        for d in devices:
            print(f'  {d[0]}: {d[1]} ({d[2]}) - {d[3]} - {d[4]} - {d[5]}')
else:
    print('\nWARNING: devices table does not exist!')

conn.close()
