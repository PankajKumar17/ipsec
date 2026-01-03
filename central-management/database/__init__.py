"""
Database initialization and configuration for Central Management Server.
"""

from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

db = SQLAlchemy()
migrate = Migrate()

def init_db(app):
    """Initialize database with Flask application."""
    db.init_app(app)
    migrate.init_app(app, db)
    
    with app.app_context():
        # Import models to register them with SQLAlchemy
        from models import device, policy, tunnel, certificate, user
        
        # Tables already exist in PostgreSQL from migration
        # db.create_all()
