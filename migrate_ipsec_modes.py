"""
Database Migration Script - Add IPsec Mode Support

Run this script to add IPsec mode columns to the tunnels table.
"""

import sys
import os
from pathlib import Path

# Add central-management directory to path
central_mgmt_path = Path(__file__).parent / 'central-management'
sys.path.insert(0, str(central_mgmt_path))

from database import db
from app import app
from sqlalchemy import text

def migrate_database():
    """Add IPsec mode support columns to tunnels table."""
    
    with app.app_context():
        print("Starting database migration...")
        
        # SQL migrations as separate statements
        migrations = [
            "ALTER TABLE tunnels ADD COLUMN IF NOT EXISTS ipsec_mode VARCHAR(50) DEFAULT 'esp-tunnel';",
            "ALTER TABLE tunnels ADD COLUMN IF NOT EXISTS encryption_algorithm VARCHAR(50) DEFAULT 'aes256';",
            "ALTER TABLE tunnels ADD COLUMN IF NOT EXISTS integrity_algorithm VARCHAR(50) DEFAULT 'sha256';",
            "ALTER TABLE tunnels ADD COLUMN IF NOT EXISTS dh_group VARCHAR(50) DEFAULT 'modp2048';",
            "CREATE INDEX IF NOT EXISTS idx_tunnels_ipsec_mode ON tunnels(ipsec_mode);",
        ]
        
        try:
            # Execute each migration using SQLAlchemy 2.0 syntax
            with db.engine.connect() as connection:
                for migration in migrations:
                    connection.execute(text(migration))
                    connection.commit()
                
                # Update existing tunnels
                update_sql = """
                UPDATE tunnels 
                SET ipsec_mode = 'esp-tunnel', 
                    encryption_algorithm = 'aes256',
                    integrity_algorithm = 'sha256',
                    dh_group = 'modp2048'
                WHERE ipsec_mode IS NULL;
                """
                connection.execute(text(update_sql))
                connection.commit()
            
            print("✓ Database migration completed successfully!")
            print("✓ Added columns: ipsec_mode, encryption_algorithm, integrity_algorithm, dh_group")
            print("✓ Updated existing tunnels with default values")
            
        except Exception as e:
            print(f"✗ Migration failed: {e}")
            print("Note: Columns may already exist. This is normal if migration was run before.")
            return False
        
        return True


if __name__ == "__main__":
    print("="*80)
    print("IPsec Modes - Database Migration")
    print("="*80)
    
    success = migrate_database()
    
    if success:
        print("\n" + "="*80)
        print("MIGRATION COMPLETE")
        print("="*80)
        print("\nNext steps:")
        print("1. Restart the central management server")
        print("2. Access the create tunnel UI at /create-tunnel")
        print("3. Test mode selection in the dashboard")
    else:
        print("\nIf columns already exist, you can safely ignore the error above.")
