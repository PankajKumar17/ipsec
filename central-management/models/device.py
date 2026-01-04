"""
Device Model - Represents network devices managed by the IPsec solution.
"""

import uuid
from datetime import datetime, timedelta
from enum import Enum

from sqlalchemy import Column, String, DateTime, Boolean, Text, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
from database import db


class OperatingSystem(str, Enum):
    """Supported operating systems."""
    WINDOWS = 'windows'
    LINUX_DEBIAN = 'linux_debian'
    LINUX_UBUNTU = 'linux_ubuntu'
    LINUX_RHEL = 'linux_rhel'
    LINUX_FEDORA = 'linux_fedora'
    LINUX_BOSS = 'linux_boss'
    LINUX = 'linux'
    MACOS = 'macos'


class DeviceStatus(str, Enum):
    """Device connection status."""
    ONLINE = 'online'
    OFFLINE = 'offline'
    PENDING = 'pending'
    ERROR = 'error'


class Device(db.Model):
    """
    Device model representing a network node running the IPsec agent.
    
    Attributes:
        id: Unique device identifier (UUID)
        name: Human-readable device name
        hostname: Network hostname
        ip_address: Primary IP address
        os_type: Operating system type
        os_version: Operating system version
        agent_version: Installed agent version
        status: Current device status
        last_seen: Last heartbeat timestamp
        registered_at: Registration timestamp
        config: Device-specific configuration (JSON)
        certificate_id: Associated certificate ID
    """
    __tablename__ = 'devices'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False, unique=True)
    hostname = Column(String(255), nullable=False)
    ip_address = Column(String(45), nullable=False)  # IPv4 or IPv6
    
    os_type = Column(
        SQLEnum(
            OperatingSystem,
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
            native_enum=False,
            length=32,
            validate_strings=True,
        ),
        nullable=False,
    )
    os_version = Column(String(50))
    agent_version = Column(String(20))
    
    status = Column(
        SQLEnum(
            DeviceStatus,
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
            native_enum=False,
            length=32,
            validate_strings=True,
        ),
        default=DeviceStatus.PENDING,
    )
    is_active = Column(Boolean, default=True)
    
    last_seen = Column(DateTime)
    registered_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Device-specific configuration
    config = Column(JSON, default=dict)
    
    # Network configuration
    local_subnets = Column(JSON, default=list)  # List of local subnets
    
    # Authentication
    api_key_hash = Column(String(255))
    certificate_id = Column(String(36))
    
    # Metadata
    description = Column(Text)
    location = Column(String(255))
    tags = Column(JSON, default=list)
    
    # Relationships
    tunnels = relationship('Tunnel', back_populates='device', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Device {self.name} ({self.os_type.value})>'
    
    def to_dict(self, include_config=False):
        """Convert device to dictionary representation."""
        # Convert UTC to IST (UTC + 5:30) for display
        last_seen_display = self.last_seen + timedelta(hours=5, minutes=30) if self.last_seen else None
        registered_at_display = self.registered_at + timedelta(hours=5, minutes=30) if self.registered_at else None

        data = {
            'id': self.id,
            'name': self.name,
            'hostname': self.hostname,
            'ip_address': self.ip_address,
            'os_type': self.os_type.value,
            'os_version': self.os_version,
            'agent_version': self.agent_version,
            'status': self.status.value,
            'is_active': self.is_active,
            'last_seen': last_seen_display.strftime('%d/%m/%Y %H:%M:%S') if last_seen_display else None,
            'registered_at': registered_at_display.strftime('%d/%m/%Y %H:%M:%S') if registered_at_display else None,
            'local_subnets': self.local_subnets,
            'description': self.description,
            'location': self.location,
            'tags': self.tags
        }
        if include_config:
            data['config'] = self.config
        return data
    
    def update_heartbeat(self):
        """Update last seen timestamp."""
        self.last_seen = datetime.utcnow()
        self.status = DeviceStatus.ONLINE
    
    @classmethod
    def get_by_name(cls, name):
        """Get device by name."""
        return cls.query.filter_by(name=name).first()
    
    @classmethod
    def get_online_devices(cls):
        """Get all online devices."""
        return cls.query.filter_by(status=DeviceStatus.ONLINE, is_active=True).all()
    
    @classmethod
    def get_by_os(cls, os_type):
        """Get devices by operating system type."""
        return cls.query.filter_by(os_type=os_type, is_active=True).all()
