"""Update tunnel states to ESTABLISHED"""
import sys
import os

# Add the central-management directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'central-management'))

from app import app
from database import db
from models.tunnel import Tunnel, TunnelState

with app.app_context():
    tunnels = Tunnel.query.all()
    
    for tunnel in tunnels:
        print(f'Updating tunnel: {tunnel.name}')
        print(f'  Old IKE State: {tunnel.ike_state}')
        
        # Update to ESTABLISHED since the tunnel is working
        tunnel.ike_state = TunnelState.ESTABLISHED
        tunnel.child_state = TunnelState.ESTABLISHED
        
        print(f'  New IKE State: {tunnel.ike_state}')
        print()
    
    db.session.commit()
    print(f'✓ Updated {len(tunnels)} tunnels to ESTABLISHED state')
