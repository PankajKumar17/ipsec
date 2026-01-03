#!/usr/bin/env python3
"""
Migrate enum values in database from member names to values
This fixes the issue where old data uses 'ESP_TUNNEL' but new code expects 'esp-tunnel'
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import text
from app import app
from database import db

# Mapping from old enum names to new enum values
IPSEC_MODE_MAPPING = {
    'ESP_TUNNEL': 'esp-tunnel',
    'ESP_TRANSPORT': 'esp-transport',
    'AH_TUNNEL': 'ah-tunnel',
    'AH_TRANSPORT': 'ah-transport',
    'ESP_AH_TUNNEL': 'esp-ah-tunnel',
    'ESP_AH_TRANSPORT': 'esp-ah-transport'
}

TUNNEL_STATE_MAPPING = {
    'CONNECTING': 'connecting',
    'ESTABLISHED': 'established',
    'REKEYING': 'rekeying',
    'DELETING': 'deleting',
    'DISCONNECTED': 'disconnected',
    'ERROR': 'error'
}


def migrate_enum_values():
    """Migrate enum values from member names to values"""
    print("Starting enum value migration...")
    
    with app.app_context():
        try:
            # Check if tunnels table exists (PostgreSQL compatible)
            check_table = text("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'tunnels'
                )
            """)
            result = db.session.execute(check_table)
            if not result.scalar():
                print("✓ Tunnels table doesn't exist yet - no migration needed")
                return
            
            # Get current data
            select_query = text("SELECT id, ipsec_mode, ike_state, child_state FROM tunnels")
            tunnels = db.session.execute(select_query).fetchall()
            
            print(f"Found {len(tunnels)} tunnels to migrate")
            
            migrated = 0
            for tunnel in tunnels:
                tunnel_id, ipsec_mode, ike_state, child_state = tunnel
                
                updates = []
                params = {'id': tunnel_id}
                
                # Migrate ipsec_mode
                if ipsec_mode in IPSEC_MODE_MAPPING:
                    new_mode = IPSEC_MODE_MAPPING[ipsec_mode]
                    updates.append("ipsec_mode = :ipsec_mode")
                    params['ipsec_mode'] = new_mode
                    print(f"  Tunnel {tunnel_id[:8]}: {ipsec_mode} → {new_mode}")
                
                # Migrate ike_state
                if ike_state in TUNNEL_STATE_MAPPING:
                    new_state = TUNNEL_STATE_MAPPING[ike_state]
                    updates.append("ike_state = :ike_state")
                    params['ike_state'] = new_state
                    print(f"  Tunnel {tunnel_id[:8]}: ike_state {ike_state} → {new_state}")
                
                # Migrate child_state
                if child_state in TUNNEL_STATE_MAPPING:
                    new_state = TUNNEL_STATE_MAPPING[child_state]
                    updates.append("child_state = :child_state")
                    params['child_state'] = new_state
                    print(f"  Tunnel {tunnel_id[:8]}: child_state {child_state} → {new_state}")
                
                # Execute update if there are changes
                if updates:
                    update_query = text(f"UPDATE tunnels SET {', '.join(updates)} WHERE id = :id")
                    db.session.execute(update_query, params)
                    migrated += 1
            
            db.session.commit()
            print(f"\n✓ Successfully migrated {migrated} tunnels")
            print("✓ Database migration complete!")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n✗ Migration failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)


if __name__ == '__main__':
    migrate_enum_values()
