#!/usr/bin/env python3
"""Add PSK column to tunnels table."""

from app import app, db
from sqlalchemy import text

with app.app_context():
    try:
        # Check if column exists
        result = db.session.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='tunnels' AND column_name='psk'"))
        if result.fetchone():
            print("PSK column already exists")
        else:
            # Add column
            db.session.execute(text("ALTER TABLE tunnels ADD COLUMN psk VARCHAR(255)"))
            db.session.commit()
            print("✅ PSK column added successfully")
    except Exception as e:
        print(f"Error: {e}")
        db.session.rollback()

