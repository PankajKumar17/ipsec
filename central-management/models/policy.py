"""
Policy Model - Represents IPsec security policies.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import Column, String, Integer, DateTime, Boolean, Text, Enum as SQLEnum, JSON, ForeignKey
from sqlalchemy.orm import relationship
from database import db


class IPsecMode(Enum):
    """IPsec operational modes."""
    ESP_TUNNEL = 'esp_tunnel'
    ESP_TRANSPORT = 'esp_transport'
    AH_TUNNEL = 'ah_tunnel'
    AH_TRANSPORT = 'ah_transport'
    ESP_AH_TUNNEL = 'esp_ah_tunnel'
    ESP_AH_TRANSPORT = 'esp_ah_transport'


class EncryptionAlgorithm(Enum):
    """Supported encryption algorithms."""
    AES128_CBC = 'aes128-cbc'
    AES256_CBC = 'aes256-cbc'
    AES128_GCM = 'aes128-gcm'
    AES256_GCM = 'aes256-gcm'
    CHACHA20_POLY1305 = 'chacha20-poly1305'
    THREE_DES = '3des-cbc'  # Legacy support


class IntegrityAlgorithm(Enum):
    """Supported integrity algorithms."""
    SHA1 = 'sha1'  # Legacy support
    SHA256 = 'sha256'
    SHA384 = 'sha384'
    SHA512 = 'sha512'
    MD5 = 'md5'  # Legacy support


class AuthMethod(Enum):
    """Authentication methods."""
    PSK = 'psk'
    CERTIFICATE = 'certificate'
    EAP = 'eap'
    EAP_TLS = 'eap-tls'


class DHGroup(Enum):
    """Diffie-Hellman groups."""
    DH14 = 14  # 2048-bit MODP
    DH15 = 15  # 3072-bit MODP
    DH16 = 16  # 4096-bit MODP
    DH19 = 19  # 256-bit ECP
    DH20 = 20  # 384-bit ECP
    DH21 = 21  # 521-bit ECP


class IKEVersion(Enum):
    """IKE protocol versions."""
    IKEV1 = 1
    IKEV2 = 2


class Policy(db.Model):
    """
    Policy model representing an IPsec security policy.
    
    A policy defines the cryptographic parameters, authentication methods,
    and traffic selectors for IPsec connections.
    """
    __tablename__ = 'policies'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text)
    
    # IPsec Mode (quoted because 'mode' is a PostgreSQL reserved word)
    mode = Column('mode', SQLEnum(IPsecMode), default=IPsecMode.ESP_TUNNEL)
    
    # IKE Configuration
    ike_version = Column(SQLEnum(IKEVersion), default=IKEVersion.IKEV2)
    ike_lifetime = Column(Integer, default=28800)  # 8 hours in seconds
    ike_rekey_margin = Column(Integer, default=300)  # 5 minutes
    
    # Phase 1 (IKE SA) Proposals
    ike_encryption = Column(SQLEnum(EncryptionAlgorithm), default=EncryptionAlgorithm.AES256_GCM)
    ike_integrity = Column(SQLEnum(IntegrityAlgorithm), default=IntegrityAlgorithm.SHA384)
    ike_dh_group = Column(SQLEnum(DHGroup), default=DHGroup.DH20)
    
    # Phase 2 (Child SA) Proposals
    esp_encryption = Column(SQLEnum(EncryptionAlgorithm), default=EncryptionAlgorithm.AES256_GCM)
    esp_integrity = Column(SQLEnum(IntegrityAlgorithm), default=IntegrityAlgorithm.SHA256)
    esp_dh_group = Column(SQLEnum(DHGroup), default=DHGroup.DH14)
    esp_lifetime = Column(Integer, default=3600)  # 1 hour in seconds
    
    # Authentication
    auth_method = Column(SQLEnum(AuthMethod), default=AuthMethod.CERTIFICATE)
    psk_value = Column(String(255))  # Encrypted PSK if using PSK auth
    
    # DPD (Dead Peer Detection)
    dpd_enabled = Column(Boolean, default=True)
    dpd_delay = Column(Integer, default=30)  # seconds
    dpd_timeout = Column(Integer, default=150)  # seconds
    
    # Traffic Encryption
    encrypt_all_traffic = Column(Boolean, default=False)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(String(36))
    
    # Relationships
    rules = relationship('PolicyRule', back_populates='policy', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Policy {self.name}>'
    
    def to_dict(self, include_rules=True):
        """Convert policy to dictionary representation."""
        data = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'mode': self.mode.value,
            'ike_version': self.ike_version.value,
            'ike_lifetime': self.ike_lifetime,
            'ike_encryption': self.ike_encryption.value,
            'ike_integrity': self.ike_integrity.value,
            'ike_dh_group': self.ike_dh_group.value,
            'esp_encryption': self.esp_encryption.value,
            'esp_integrity': self.esp_integrity.value,
            'esp_dh_group': self.esp_dh_group.value,
            'esp_lifetime': self.esp_lifetime,
            'auth_method': self.auth_method.value,
            'dpd_enabled': self.dpd_enabled,
            'dpd_delay': self.dpd_delay,
            'dpd_timeout': self.dpd_timeout,
            'encrypt_all_traffic': self.encrypt_all_traffic,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
        if include_rules:
            data['rules'] = [rule.to_dict() for rule in self.rules]
        return data
    
    def get_ike_proposal(self):
        """Get IKE proposal string for configuration."""
        return f"{self.ike_encryption.value}-{self.ike_integrity.value}-modp{self.ike_dh_group.value * 256}"
    
    def get_esp_proposal(self):
        """Get ESP proposal string for configuration."""
        return f"{self.esp_encryption.value}-{self.esp_integrity.value}-modp{self.esp_dh_group.value * 256}"


class PolicyRule(db.Model):
    """
    PolicyRule model representing traffic selectors and tunnel configurations.
    """
    __tablename__ = 'policy_rules'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    policy_id = Column(String(36), ForeignKey('policies.id'), nullable=False)
    
    name = Column(String(255), nullable=False)
    description = Column(Text)
    priority = Column(Integer, default=100)
    
    # Traffic Selectors
    local_subnet = Column(String(50))  # CIDR notation: 10.0.0.0/24
    remote_subnet = Column(String(50))
    local_port = Column(String(20))  # Port or range: 443 or 1024-65535
    remote_port = Column(String(20))
    protocol = Column(String(20))  # any, tcp, udp, icmp, esp, ah
    
    # Remote Gateway
    remote_gateway = Column(String(45))  # IP address of remote peer
    remote_id = Column(String(255))  # Remote identity (FQDN or email)
    
    # Tunnel Type
    tunnel_type = Column(String(20), default='site-to-site')  # site-to-site, host-to-host, remote-access
    
    # Action
    action = Column(String(20), default='encrypt')  # encrypt, bypass, drop
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    policy = relationship('Policy', back_populates='rules')
    
    def __repr__(self):
        return f'<PolicyRule {self.name}>'
    
    def to_dict(self):
        """Convert rule to dictionary representation."""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'priority': self.priority,
            'local_subnet': self.local_subnet,
            'remote_subnet': self.remote_subnet,
            'local_port': self.local_port,
            'remote_port': self.remote_port,
            'protocol': self.protocol,
            'remote_gateway': self.remote_gateway,
            'remote_id': self.remote_id,
            'tunnel_type': self.tunnel_type,
            'action': self.action,
            'is_active': self.is_active
        }
