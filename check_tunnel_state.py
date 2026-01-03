"""Check tunnel states in database"""
import sys
import os

# Add the central-management directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'central-management'))

from app import app
from database import db
from models.tunnel import Tunnel, TunnelState

with app.app_context():
    tunnels = Tunnel.query.all()
    print(f'\nTotal tunnels in database: {len(tunnels)}\n')
    
    if tunnels:
        for t in tunnels:
            print(f'Tunnel: {t.name}')
            print(f'  ID: {t.id}')
            print(f'  IKE State: {t.ike_state}')
            print(f'  Child State: {t.child_state}')
            print(f'  Active: {t.is_active}')
            print(f'  Device ID: {t.device_id}')
            print(f'  Remote Gateway: {t.remote_gateway}')
            print(f'  Bytes In: {t.bytes_in}')
            print(f'  Bytes Out: {t.bytes_out}')
            print()
    else:
        print('No tunnels found in database!')
