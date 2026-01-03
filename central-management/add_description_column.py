"""
Add description column to tunnels table
"""
from app import app, db
from sqlalchemy import text

def add_description_column():
    """Add description column to tunnels table if it doesn't exist."""
    with app.app_context():
        try:
            # Check if description column exists
            result = db.session.execute(text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name='tunnels' AND column_name='description'
            """))
            
            if result.fetchone():
                print("✓ Description column already exists")
                return
            
            # Add description column
            db.session.execute(text("""
                ALTER TABLE tunnels ADD COLUMN description TEXT
            """))
            
            db.session.commit()
            print("✓ Successfully added description column to tunnels table")
            
        except Exception as e:
            db.session.rollback()
            print(f"✗ Error adding description column: {e}")

if __name__ == '__main__':
    print("Adding description column to tunnels table...")
    add_description_column()
