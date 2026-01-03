"""
User Model - Represents administrators and API users.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import Column, String, DateTime, Boolean, Text, Enum as SQLEnum, JSON, Integer
from werkzeug.security import generate_password_hash, check_password_hash
from database import db


class UserRole(Enum):
    """User roles."""
    ADMIN = 'admin'
    OPERATOR = 'operator'
    VIEWER = 'viewer'
    API = 'api'


class User(db.Model):
    """
    User model for authentication and authorization.
    """
    __tablename__ = 'users'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(80), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    
    # Profile
    full_name = Column(String(255))
    role = Column(SQLEnum(UserRole), default=UserRole.VIEWER)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    
    # API Access
    api_key = Column(String(64), unique=True)
    api_key_expires = Column(DateTime)
    
    # Two-Factor Authentication
    totp_secret = Column(String(32))
    totp_enabled = Column(Boolean, default=False)
    
    # Session Management
    last_login = Column(DateTime)
    last_login_ip = Column(String(45))
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime)
    
    # Preferences
    preferences = Column(JSON, default=dict)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<User {self.username}>'
    
    def set_password(self, password):
        """Hash and set the password."""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verify the password."""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary representation."""
        data = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'role': self.role.value,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'totp_enabled': self.totp_enabled,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        if include_sensitive:
            data['api_key'] = self.api_key
        return data
    
    def update_login(self, ip_address):
        """Update last login information."""
        self.last_login = datetime.utcnow()
        self.last_login_ip = ip_address
        self.failed_login_attempts = 0
    
    def record_failed_login(self):
        """Record failed login attempt."""
        self.failed_login_attempts = (self.failed_login_attempts or 0) + 1
        # Lock account after 5 failed attempts
        if self.failed_login_attempts >= 5:
            from datetime import timedelta
            self.locked_until = datetime.utcnow() + timedelta(minutes=30)
    
    @property
    def is_locked(self):
        """Check if account is locked."""
        if self.locked_until:
            return datetime.utcnow() < self.locked_until
        return False
    
    def generate_api_key(self):
        """Generate a new API key."""
        import secrets
        self.api_key = secrets.token_hex(32)
        return self.api_key
    
    def has_permission(self, permission):
        """Check if user has a specific permission."""
        permissions = {
            UserRole.ADMIN: ['read', 'write', 'delete', 'admin'],
            UserRole.OPERATOR: ['read', 'write'],
            UserRole.VIEWER: ['read'],
            UserRole.API: ['read', 'write']
        }
        return permission in permissions.get(self.role, [])
    
    @classmethod
    def get_by_username(cls, username):
        """Get user by username."""
        return cls.query.filter_by(username=username).first()
    
    @classmethod
    def get_by_email(cls, email):
        """Get user by email."""
        return cls.query.filter_by(email=email).first()
    
    @classmethod
    def get_by_api_key(cls, api_key):
        """Get user by API key."""
        return cls.query.filter_by(api_key=api_key, is_active=True).first()
