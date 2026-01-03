"""
Certificate Revocation List (CRL) Manager

Handles generation and management of CRLs for revoked certificates.
"""

import os
from datetime import datetime, timedelta
from typing import List, Optional

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend

from database import db
from models.certificate import Certificate, CertificateStatus


class CRLManager:
    """Manages Certificate Revocation Lists."""
    
    def __init__(self, ca_cert_path: str, ca_key_path: str, crl_path: str):
        """
        Initialize CRL Manager.
        
        Args:
            ca_cert_path: Path to CA certificate
            ca_key_path: Path to CA private key
            crl_path: Path to save CRL
        """
        self.ca_cert_path = ca_cert_path
        self.ca_key_path = ca_key_path
        self.crl_path = crl_path
        
        self._ca_cert = None
        self._ca_key = None
    
    @property
    def ca_cert(self):
        """Load and cache CA certificate."""
        if self._ca_cert is None and os.path.exists(self.ca_cert_path):
            with open(self.ca_cert_path, 'rb') as f:
                self._ca_cert = x509.load_pem_x509_certificate(
                    f.read(),
                    default_backend()
                )
        return self._ca_cert
    
    @property
    def ca_key(self):
        """Load and cache CA private key."""
        if self._ca_key is None and os.path.exists(self.ca_key_path):
            with open(self.ca_key_path, 'rb') as f:
                self._ca_key = serialization.load_pem_private_key(
                    f.read(),
                    password=None,
                    backend=default_backend()
                )
        return self._ca_key
    
    def generate_crl(
        self,
        next_update_days: int = 30
    ) -> bytes:
        """
        Generate CRL from revoked certificates in database.
        
        Args:
            next_update_days: Days until next CRL update
        
        Returns:
            CRL in PEM format
        """
        if not self.ca_cert or not self.ca_key:
            raise RuntimeError("CA certificate or key not available")
        
        # Get revoked certificates from database
        revoked_certs = Certificate.query.filter_by(
            status=CertificateStatus.REVOKED
        ).all()
        
        # Build CRL
        builder = x509.CertificateRevocationListBuilder()
        builder = builder.issuer_name(self.ca_cert.subject)
        builder = builder.last_update(datetime.utcnow())
        builder = builder.next_update(
            datetime.utcnow() + timedelta(days=next_update_days)
        )
        
        # Add revoked certificates
        for cert in revoked_certs:
            # Parse serial number
            serial = int(cert.serial_number, 16)
            
            # Determine revocation reason
            reason_map = {
                'unspecified': x509.ReasonFlags.unspecified,
                'key_compromise': x509.ReasonFlags.key_compromise,
                'ca_compromise': x509.ReasonFlags.ca_compromise,
                'affiliation_changed': x509.ReasonFlags.affiliation_changed,
                'superseded': x509.ReasonFlags.superseded,
                'cessation_of_operation': x509.ReasonFlags.cessation_of_operation,
                'certificate_hold': x509.ReasonFlags.certificate_hold,
                'remove_from_crl': x509.ReasonFlags.remove_from_crl,
                'privilege_withdrawn': x509.ReasonFlags.privilege_withdrawn,
                'aa_compromise': x509.ReasonFlags.aa_compromise,
            }
            
            reason = reason_map.get(
                cert.revocation_reason,
                x509.ReasonFlags.unspecified
            )
            
            # Create revoked certificate entry
            revoked_cert = x509.RevokedCertificateBuilder().serial_number(
                serial
            ).revocation_date(
                cert.revoked_at or datetime.utcnow()
            ).add_extension(
                x509.CRLReason(reason),
                critical=False
            ).build(default_backend())
            
            builder = builder.add_revoked_certificate(revoked_cert)
        
        # Sign CRL
        crl = builder.sign(self.ca_key, hashes.SHA384(), default_backend())
        
        # Return PEM encoded
        return crl.public_bytes(serialization.Encoding.PEM)
    
    def save_crl(self, next_update_days: int = 30) -> str:
        """
        Generate and save CRL to file.
        
        Args:
            next_update_days: Days until next CRL update
        
        Returns:
            Path to saved CRL
        """
        crl_pem = self.generate_crl(next_update_days)
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.crl_path), exist_ok=True)
        
        # Save to file
        with open(self.crl_path, 'wb') as f:
            f.write(crl_pem)
        
        return self.crl_path
    
    def get_crl(self) -> Optional[bytes]:
        """
        Get current CRL from file.
        
        Returns:
            CRL in PEM format or None
        """
        if os.path.exists(self.crl_path):
            with open(self.crl_path, 'rb') as f:
                return f.read()
        return None
    
    def is_certificate_revoked(self, serial_number: str) -> bool:
        """
        Check if a certificate is revoked.
        
        Args:
            serial_number: Certificate serial number (hex string)
        
        Returns:
            True if revoked
        """
        cert = Certificate.query.filter_by(
            serial_number=serial_number,
            status=CertificateStatus.REVOKED
        ).first()
        
        return cert is not None
    
    def revoke_certificate(
        self,
        serial_number: str,
        reason: str = 'unspecified'
    ) -> bool:
        """
        Revoke a certificate and update CRL.
        
        Args:
            serial_number: Certificate serial number
            reason: Revocation reason
        
        Returns:
            True if successful
        """
        cert = Certificate.get_by_serial(serial_number)
        
        if not cert:
            return False
        
        # Mark as revoked in database
        cert.revoke(reason)
        db.session.commit()
        
        # Regenerate CRL
        try:
            self.save_crl()
            return True
        except Exception:
            return False
