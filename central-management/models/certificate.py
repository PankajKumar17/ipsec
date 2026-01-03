"""
Certificate Model - Represents X.509 certificates for IPsec authentication.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import Column, String, DateTime, Boolean, Text, Enum as SQLEnum, LargeBinary
from database import db


class CertificateType(Enum):
    """Certificate types."""
    CA = 'ca'
    SERVER = 'server'
    CLIENT = 'client'
    DEVICE = 'device'


class CertificateStatus(Enum):
    """Certificate status."""
    ACTIVE = 'active'
    REVOKED = 'revoked'
    EXPIRED = 'expired'
    PENDING = 'pending'


class Certificate(db.Model):
    """
    Certificate model representing an X.509 certificate.
    """
    __tablename__ = 'certificates'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Certificate Info
    serial_number = Column(String(100), unique=True)
    common_name = Column(String(255), nullable=False)
    subject = Column(Text, nullable=False)
    issuer = Column(Text)
    
    # Certificate Type
    cert_type = Column(SQLEnum(CertificateType), default=CertificateType.DEVICE)
    status = Column(SQLEnum(CertificateStatus), default=CertificateStatus.ACTIVE)
    
    # Validity
    not_before = Column(DateTime, nullable=False)
    not_after = Column(DateTime, nullable=False)
    
    # Certificate Data (PEM encoded)
    certificate_pem = Column(Text, nullable=False)
    # Private key is NOT stored here - only reference
    key_id = Column(String(100))
    
    # Fingerprints
    sha1_fingerprint = Column(String(59))  # With colons
    sha256_fingerprint = Column(String(95))  # With colons
    
    # Extensions
    key_usage = Column(Text)  # JSON list of key usages
    extended_key_usage = Column(Text)  # JSON list
    san = Column(Text)  # Subject Alternative Names (JSON)
    
    # Association
    device_id = Column(String(36))
    
    # Revocation
    revoked_at = Column(DateTime)
    revocation_reason = Column(String(255))
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(String(36))
    
    def __repr__(self):
        return f'<Certificate {self.common_name} ({self.serial_number})>'
    
    def to_dict(self, include_pem=False):
        """Convert certificate to dictionary representation."""
        data = {
            'id': self.id,
            'serial_number': self.serial_number,
            'common_name': self.common_name,
            'subject': self.subject,
            'issuer': self.issuer,
            'cert_type': self.cert_type.value,
            'status': self.status.value,
            'not_before': self.not_before.isoformat() if self.not_before else None,
            'not_after': self.not_after.isoformat() if self.not_after else None,
            'sha1_fingerprint': self.sha1_fingerprint,
            'sha256_fingerprint': self.sha256_fingerprint,
            'device_id': self.device_id,
            'revoked_at': self.revoked_at.isoformat() if self.revoked_at else None,
            'revocation_reason': self.revocation_reason,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'days_until_expiry': self.days_until_expiry
        }
        if include_pem:
            data['certificate_pem'] = self.certificate_pem
        return data
    
    @property
    def is_valid(self):
        """Check if certificate is currently valid."""
        now = datetime.utcnow()
        return (self.status == CertificateStatus.ACTIVE and
                self.not_before <= now <= self.not_after)
    
    @property
    def is_expired(self):
        """Check if certificate is expired."""
        return datetime.utcnow() > self.not_after
    
    @property
    def days_until_expiry(self):
        """Get days until certificate expires."""
        if self.not_after:
            delta = self.not_after - datetime.utcnow()
            return max(0, delta.days)
        return None
    
    def revoke(self, reason='unspecified'):
        """Revoke the certificate."""
        self.status = CertificateStatus.REVOKED
        self.revoked_at = datetime.utcnow()
        self.revocation_reason = reason
    
    @classmethod
    def get_active_certificates(cls):
        """Get all active certificates."""
        return cls.query.filter_by(status=CertificateStatus.ACTIVE).all()
    
    @classmethod
    def get_expiring_certificates(cls, days=30):
        """Get certificates expiring within specified days."""
        from datetime import timedelta
        expiry_threshold = datetime.utcnow() + timedelta(days=days)
        return cls.query.filter(
            cls.status == CertificateStatus.ACTIVE,
            cls.not_after <= expiry_threshold
        ).all()
    
    @classmethod
    def get_by_serial(cls, serial_number):
        """Get certificate by serial number."""
        return cls.query.filter_by(serial_number=serial_number).first()
    
    @classmethod
    def get_by_device(cls, device_id):
        """Get certificates for a device."""
        return cls.query.filter_by(device_id=device_id, status=CertificateStatus.ACTIVE).all()
