"""
Create tunnel_statuses table
"""
from app import app, db
from sqlalchemy import text

def create_tunnel_statuses_table():
    """Create tunnel_statuses table if it doesn't exist."""
    with app.app_context():
        try:
            # Check if table exists
            result = db.session.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_name='tunnel_statuses'
            """))
            
            if result.fetchone():
                print("✓ tunnel_statuses table already exists")
                return
            
            # Create tunnel_statuses table
            db.session.execute(text("""
                CREATE TABLE tunnel_statuses (
                    id VARCHAR(36) PRIMARY KEY,
                    tunnel_id VARCHAR(36) NOT NULL,
                    ike_state VARCHAR(50),
                    child_state VARCHAR(50),
                    bytes_in BIGINT DEFAULT 0,
                    bytes_out BIGINT DEFAULT 0,
                    packets_in BIGINT DEFAULT 0,
                    packets_out BIGINT DEFAULT 0,
                    latency_ms INTEGER,
                    packet_loss_percent INTEGER,
                    error_message TEXT,
                    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (tunnel_id) REFERENCES tunnels(id) ON DELETE CASCADE
                )
            """))
            
            db.session.commit()
            print("✓ Successfully created tunnel_statuses table")
            
        except Exception as e:
            db.session.rollback()
            print(f"✗ Error creating tunnel_statuses table: {e}")
            raise

if __name__ == '__main__':
    print("Creating tunnel_statuses table...")
    create_tunnel_statuses_table()
