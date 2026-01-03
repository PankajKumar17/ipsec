"""
Tunnel Model - Represents IPsec tunnels between devices.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import Column, String, Integer, BigInteger, DateTime, Boolean, Text, Enum as SQLEnum, JSON, ForeignKey
from sqlalchemy.orm import relationship
from database import db


class TunnelState(Enum):
    """IPsec tunnel states."""
    CONNECTING = 'connecting'
    ESTABLISHED = 'established'
    REKEYING = 'rekeying'
    DELETING = 'deleting'
    DISCONNECTED = 'disconnected'
    ERROR = 'error'


class IPsecMode(Enum):
    """IPsec operation modes."""
    ESP_TUNNEL = 'esp-tunnel'
    ESP_TRANSPORT = 'esp-transport'
    AH_TUNNEL = 'ah-tunnel'
    AH_TRANSPORT = 'ah-transport'
    ESP_AH_TUNNEL = 'esp-ah-tunnel'
    ESP_AH_TRANSPORT = 'esp-ah-transport'


class Tunnel(db.Model):
    """
    Tunnel model representing an IPsec tunnel between two endpoints.
    """
    __tablename__ = 'tunnels'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    # Endpoints
    device_id = Column(String(36), ForeignKey('devices.id'), nullable=False)
    local_address = Column(String(45), nullable=False)
    local_subnet = Column(String(50))
    remote_gateway = Column(String(45), nullable=False)
    remote_subnet = Column(String(50))
    remote_id = Column(String(255))
    
    # IPsec Mode - use enum values (e.g., 'esp-tunnel') not names (e.g., 'ESP_TUNNEL')
    ipsec_mode = Column(SQLEnum(IPsecMode, values_callable=lambda obj: [e.value for e in obj]), 
                       default=IPsecMode.ESP_TUNNEL)
    encryption_algorithm = Column(String(50), default='aes256')
    integrity_algorithm = Column(String(50), default='sha256')
    dh_group = Column(String(50), default='modp2048')
    psk = Column(String(255))  # Pre-shared Key
    
    # Policy Reference
    policy_id = Column(String(36), ForeignKey('policies.id'))
    
    # IKE SA Info
    ike_spi_initiator = Column(String(50))
    ike_spi_responder = Column(String(50))
    ike_version = Column(Integer, default=2)
    ike_state = Column(SQLEnum(TunnelState, values_callable=lambda obj: [e.value for e in obj]), 
                      default=TunnelState.DISCONNECTED)
    ike_established_at = Column(DateTime)
    ike_rekey_at = Column(DateTime)
    
    # Child SA Info
    child_spi_in = Column(String(50))
    child_spi_out = Column(String(50))
    child_state = Column(SQLEnum(TunnelState, values_callable=lambda obj: [e.value for e in obj]), 
                         default=TunnelState.DISCONNECTED)
    child_established_at = Column(DateTime)
    child_rekey_at = Column(DateTime)
    
    # Traffic Statistics
    bytes_in = Column(BigInteger, default=0)
    bytes_out = Column(BigInteger, default=0)
    packets_in = Column(BigInteger, default=0)
    packets_out = Column(BigInteger, default=0)
    
    # Status
    is_active = Column(Boolean, default=True)
    auto_start = Column(Boolean, default=True)
    
    # Error Tracking
    last_error = Column(Text)
    error_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_status_update = Column(DateTime)
    
    # Configuration
    config = Column(JSON, default=dict)
    
    # Relationships
    device = relationship('Device', back_populates='tunnels')
    statuses = relationship('TunnelStatus', back_populates='tunnel', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Tunnel {self.name}: {self.local_address} <-> {self.remote_gateway}>'
    
    def to_dict(self, include_stats=True):
        """Convert tunnel to dictionary representation."""
        data = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'device_id': self.device_id,
            'local_address': self.local_address,
            'local_subnet': self.local_subnet,
            'remote_gateway': self.remote_gateway,
            'remote_subnet': self.remote_subnet,
            'remote_id': self.remote_id,
            'policy_id': self.policy_id,
            'ipsec_mode': self.ipsec_mode.value if self.ipsec_mode else 'esp-tunnel',
            'encryption': self.encryption_algorithm,
            'encryption_algorithm': self.encryption_algorithm,
            'integrity': self.integrity_algorithm,
            'integrity_algorithm': self.integrity_algorithm,
            'dh_group': self.dh_group,
            'psk': self.psk,  # Include PSK for agent configuration
            'ike_version': str(self.ike_version) if self.ike_version else 'ikev2',
            'pfs': 'yes',
            'ike_state': self.ike_state.value if self.ike_state else None,
            'child_state': self.child_state.value if self.child_state else None,
            'is_active': self.is_active,
            'auto_start': self.auto_start,
            'last_error': self.last_error,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_status_update': self.last_status_update.isoformat() if self.last_status_update else None
        }
        if include_stats:
            data['stats'] = {
                'bytes_in': self.bytes_in,
                'bytes_out': self.bytes_out,
                'packets_in': self.packets_in,
                'packets_out': self.packets_out
            }
        return data
    
    def update_state(self, ike_state=None, child_state=None):
        """Update tunnel state."""
        if ike_state:
            self.ike_state = TunnelState(ike_state.lower())
        if child_state:
            self.child_state = TunnelState(child_state.lower())
        self.last_status_update = datetime.utcnow()
    
    def update_stats(self, bytes_in=0, bytes_out=0, packets_in=0, packets_out=0):
        """Update traffic statistics."""
        self.bytes_in = bytes_in
        self.bytes_out = bytes_out
        self.packets_in = packets_in
        self.packets_out = packets_out
        self.updated_at = datetime.utcnow()
    
    def record_error(self, error_message):
        """Record an error."""
        self.last_error = error_message
        self.error_count += 1
        self.ike_state = TunnelState.ERROR
        self.child_state = TunnelState.ERROR
        self.last_status_update = datetime.utcnow()
    
    @property
    def is_connected(self):
        """Check if tunnel is fully established."""
        return (self.ike_state == TunnelState.ESTABLISHED and 
                self.child_state == TunnelState.ESTABLISHED)


class TunnelStatus(db.Model):
    """
    TunnelStatus model for tracking tunnel status history.
    """
    __tablename__ = 'tunnel_statuses'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tunnel_id = Column(String(36), ForeignKey('tunnels.id'), nullable=False)
    
    ike_state = Column(SQLEnum(TunnelState))
    child_state = Column(SQLEnum(TunnelState))
    
    bytes_in = Column(BigInteger, default=0)
    bytes_out = Column(BigInteger, default=0)
    packets_in = Column(BigInteger, default=0)
    packets_out = Column(BigInteger, default=0)
    
    # Latency and performance
    latency_ms = Column(Integer)
    packet_loss_percent = Column(Integer)
    
    error_message = Column(Text)
    recorded_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    tunnel = relationship('Tunnel', back_populates='statuses')
    
    def __repr__(self):
        return f'<TunnelStatus {self.tunnel_id} at {self.recorded_at}>'
    
    def to_dict(self):
        """Convert to dictionary."""
        return {
            'id': self.id,
            'tunnel_id': self.tunnel_id,
            'ike_state': self.ike_state.value if self.ike_state else None,
            'child_state': self.child_state.value if self.child_state else None,
            'bytes_in': self.bytes_in,
            'bytes_out': self.bytes_out,
            'packets_in': self.packets_in,
            'packets_out': self.packets_out,
            'latency_ms': self.latency_ms,
            'packet_loss_percent': self.packet_loss_percent,
            'error_message': self.error_message,
            'recorded_at': self.recorded_at.isoformat() if self.recorded_at else None
        }
