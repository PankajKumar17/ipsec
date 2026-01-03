"""
Certificate Manager Service

Handles X.509 certificate generation, validation, and revocation
for IPsec authentication.
"""

import os
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend

from database import db
from models.certificate import Certificate, CertificateType, CertificateStatus


class CertificateManager:
    """
    Manages X.509 certificates for IPsec authentication.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Certificate Manager.
        
        Args:
            config: PKI configuration dictionary
        """
        self.config = config
        self.ca_cert_path = config.get('ca_cert', '/etc/ipsec/pki/ca/ca-cert.pem')
        self.ca_key_path = config.get('ca_key', '/etc/ipsec/pki/ca/ca-key.pem')
        self.crl_path = config.get('crl_path', '/etc/ipsec/pki/crl/ca-crl.pem')
        self.key_size = config.get('key_size', 4096)
        self.hash_algorithm = config.get('hash_algorithm', 'sha384')
        self.cert_validity_days = config.get('cert_validity_days', 365)
        
        self._ca_cert = None
        self._ca_key = None
    
    @property
    def ca_cert(self):
        """Load and cache CA certificate."""
        if self._ca_cert is None and os.path.exists(self.ca_cert_path):
            with open(self.ca_cert_path, 'rb') as f:
                self._ca_cert = x509.load_pem_x509_certificate(f.read(), default_backend())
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
    
    def generate_certificate(
        self,
        common_name: str,
        cert_type: CertificateType = CertificateType.DEVICE,
        device_id: Optional[str] = None,
        validity_days: Optional[int] = None,
        san: List[str] = None,
        key_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate a new X.509 certificate.
        
        Args:
            common_name: Certificate common name
            cert_type: Type of certificate
            device_id: Associated device ID
            validity_days: Certificate validity period
            san: Subject Alternative Names
            key_size: RSA key size
        
        Returns:
            Dictionary containing certificate and private key
        """
        if not self.ca_cert or not self.ca_key:
            raise RuntimeError("CA certificate or key not available")
        
        key_size = key_size or self.key_size
        validity_days = validity_days or self.cert_validity_days
        san = san or []
        
        # Generate private key
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size,
            backend=default_backend()
        )
        
        # Build subject
        subject = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Delhi"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Unified IPsec Solution"),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, cert_type.value.upper()),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ])
        
        # Generate serial number
        serial_number = x509.random_serial_number()
        
        # Calculate validity
        not_before = datetime.utcnow()
        not_after = not_before + timedelta(days=validity_days)
        
        # Build certificate
        builder = x509.CertificateBuilder()
        builder = builder.subject_name(subject)
        builder = builder.issuer_name(self.ca_cert.subject)
        builder = builder.public_key(private_key.public_key())
        builder = builder.serial_number(serial_number)
        builder = builder.not_valid_before(not_before)
        builder = builder.not_valid_after(not_after)
        
        # Add extensions
        builder = self._add_extensions(builder, cert_type, san)
        
        # Sign certificate
        hash_algo = self._get_hash_algorithm()
        certificate = builder.sign(self.ca_key, hash_algo, default_backend())
        
        # Serialize to PEM
        cert_pem = certificate.public_bytes(serialization.Encoding.PEM).decode('utf-8')
        key_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')
        
        # Calculate fingerprints
        sha1_fp = self._format_fingerprint(certificate.fingerprint(hashes.SHA1()))
        sha256_fp = self._format_fingerprint(certificate.fingerprint(hashes.SHA256()))
        
        # Store certificate in database
        cert_record = Certificate(
            serial_number=format(serial_number, 'x'),
            common_name=common_name,
            subject=subject.rfc4514_string(),
            issuer=self.ca_cert.subject.rfc4514_string(),
            cert_type=cert_type,
            status=CertificateStatus.ACTIVE,
            not_before=not_before,
            not_after=not_after,
            certificate_pem=cert_pem,
            sha1_fingerprint=sha1_fp,
            sha256_fingerprint=sha256_fp,
            device_id=device_id
        )
        
        db.session.add(cert_record)
        db.session.commit()
        
        return {
            'certificate': cert_record,
            'certificate_pem': cert_pem,
            'private_key_pem': key_pem,
            'serial_number': format(serial_number, 'x'),
            'fingerprint_sha256': sha256_fp
        }
    
    def _add_extensions(
        self, 
        builder: x509.CertificateBuilder, 
        cert_type: CertificateType,
        san: List[str]
    ) -> x509.CertificateBuilder:
        """Add appropriate extensions based on certificate type."""
        
        # Basic Constraints
        if cert_type == CertificateType.CA:
            builder = builder.add_extension(
                x509.BasicConstraints(ca=True, path_length=0),
                critical=True
            )
        else:
            builder = builder.add_extension(
                x509.BasicConstraints(ca=False, path_length=None),
                critical=True
            )
        
        # Key Usage
        if cert_type == CertificateType.CA:
            builder = builder.add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=True,
                    crl_sign=True,
                    encipher_only=False,
                    decipher_only=False
                ),
                critical=True
            )
        else:
            builder = builder.add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,
                    key_encipherment=True,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=False,
                    crl_sign=False,
                    encipher_only=False,
                    decipher_only=False
                ),
                critical=True
            )
        
        # Extended Key Usage for IPsec
        if cert_type != CertificateType.CA:
            builder = builder.add_extension(
                x509.ExtendedKeyUsage([
                    ExtendedKeyUsageOID.CLIENT_AUTH,
                    ExtendedKeyUsageOID.SERVER_AUTH,
                    x509.ObjectIdentifier("1.3.6.1.5.5.8.2.2"),  # IPSec IKE Intermediate
                ]),
                critical=False
            )
        
        # Subject Alternative Names
        if san:
            san_entries = []
            for entry in san:
                if entry.startswith('IP:'):
                    from ipaddress import ip_address
                    san_entries.append(x509.IPAddress(ip_address(entry[3:])))
                elif entry.startswith('DNS:'):
                    san_entries.append(x509.DNSName(entry[4:]))
                elif entry.startswith('email:'):
                    san_entries.append(x509.RFC822Name(entry[6:]))
                else:
                    san_entries.append(x509.DNSName(entry))
            
            if san_entries:
                builder = builder.add_extension(
                    x509.SubjectAlternativeName(san_entries),
                    critical=False
                )
        
        return builder
    
    def _get_hash_algorithm(self):
        """Get hash algorithm for signing."""
        algorithms = {
            'sha256': hashes.SHA256(),
            'sha384': hashes.SHA384(),
            'sha512': hashes.SHA512()
        }
        return algorithms.get(self.hash_algorithm, hashes.SHA384())
    
    def _format_fingerprint(self, fingerprint: bytes) -> str:
        """Format fingerprint as colon-separated hex string."""
        return ':'.join(format(b, '02X') for b in fingerprint)
    
    def verify_certificate(self, cert_pem: str) -> Dict[str, Any]:
        """
        Verify a certificate against the CA.
        
        Args:
            cert_pem: Certificate in PEM format
        
        Returns:
            Dictionary with verification result
        """
        try:
            cert = x509.load_pem_x509_certificate(
                cert_pem.encode('utf-8'), 
                default_backend()
            )
            
            # Check issuer
            if cert.issuer != self.ca_cert.subject:
                return {
                    'valid': False,
                    'message': 'Certificate not issued by this CA'
                }
            
            # Check validity period
            now = datetime.utcnow()
            if now < cert.not_valid_before or now > cert.not_valid_after:
                return {
                    'valid': False,
                    'message': 'Certificate is not within validity period'
                }
            
            # Check revocation status
            serial_hex = format(cert.serial_number, 'x')
            db_cert = Certificate.get_by_serial(serial_hex)
            
            if db_cert and db_cert.status == CertificateStatus.REVOKED:
                return {
                    'valid': False,
                    'message': 'Certificate has been revoked',
                    'is_revoked': True
                }
            
            # Verify signature
            try:
                self.ca_cert.public_key().verify(
                    cert.signature,
                    cert.tbs_certificate_bytes,
                    cert.signature_algorithm_parameters
                )
            except Exception:
                return {
                    'valid': False,
                    'message': 'Certificate signature verification failed'
                }
            
            return {
                'valid': True,
                'subject': cert.subject.rfc4514_string(),
                'issuer': cert.issuer.rfc4514_string(),
                'not_before': cert.not_valid_before.isoformat(),
                'not_after': cert.not_valid_after.isoformat(),
                'serial_number': serial_hex,
                'is_revoked': False
            }
            
        except Exception as e:
            return {
                'valid': False,
                'message': f'Certificate parsing failed: {str(e)}'
            }
    
    def update_crl(self) -> str:
        """
        Update the Certificate Revocation List.
        
        Returns:
            CRL in PEM format
        """
        if not self.ca_cert or not self.ca_key:
            raise RuntimeError("CA certificate or key not available")
        
        # Get revoked certificates
        revoked_certs = Certificate.query.filter_by(
            status=CertificateStatus.REVOKED
        ).all()
        
        # Build CRL
        builder = x509.CertificateRevocationListBuilder()
        builder = builder.issuer_name(self.ca_cert.subject)
        builder = builder.last_update(datetime.utcnow())
        builder = builder.next_update(datetime.utcnow() + timedelta(days=7))
        
        # Add revoked certificates
        for cert in revoked_certs:
            revoked = x509.RevokedCertificateBuilder()
            revoked = revoked.serial_number(int(cert.serial_number, 16))
            revoked = revoked.revocation_date(cert.revoked_at or datetime.utcnow())
            builder = builder.add_revoked_certificate(revoked.build(default_backend()))
        
        # Sign CRL
        hash_algo = self._get_hash_algorithm()
        crl = builder.sign(self.ca_key, hash_algo, default_backend())
        
        # Serialize to PEM
        crl_pem = crl.public_bytes(serialization.Encoding.PEM).decode('utf-8')
        
        # Write to file
        os.makedirs(os.path.dirname(self.crl_path), exist_ok=True)
        with open(self.crl_path, 'w') as f:
            f.write(crl_pem)
        
        return crl_pem
    
    def check_expiry(self, days: int = 30) -> List[Certificate]:
        """
        Check for certificates expiring within specified days.
        
        Args:
            days: Number of days to check
        
        Returns:
            List of expiring certificates
        """
        expiring = Certificate.get_expiring_certificates(days)
        
        # Update expired certificates
        for cert in expiring:
            if cert.is_expired:
                cert.status = CertificateStatus.EXPIRED
        
        db.session.commit()
        
        return expiring


def setup_ca(
    common_name: str = "Unified IPsec Solution CA",
    validity_years: int = 10,
    key_size: int = 4096,
    output_dir: str = "/etc/ipsec/pki/ca"
) -> Dict[str, str]:
    """
    Set up a new Certificate Authority.
    
    Args:
        common_name: CA common name
        validity_years: CA certificate validity in years
        key_size: RSA key size
        output_dir: Output directory for CA files
    
    Returns:
        Paths to generated files
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate CA private key
    ca_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=key_size,
        backend=default_backend()
    )
    
    # Build CA subject
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Delhi"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Unified IPsec Solution"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Certificate Authority"),
        x509.NameAttribute(NameOID.COMMON_NAME, common_name),
    ])
    
    # Build CA certificate
    now = datetime.utcnow()
    builder = x509.CertificateBuilder()
    builder = builder.subject_name(subject)
    builder = builder.issuer_name(subject)
    builder = builder.public_key(ca_key.public_key())
    builder = builder.serial_number(x509.random_serial_number())
    builder = builder.not_valid_before(now)
    builder = builder.not_valid_after(now + timedelta(days=validity_years * 365))
    
    # Add CA extensions
    builder = builder.add_extension(
        x509.BasicConstraints(ca=True, path_length=0),
        critical=True
    )
    builder = builder.add_extension(
        x509.KeyUsage(
            digital_signature=True,
            content_commitment=False,
            key_encipherment=False,
            data_encipherment=False,
            key_agreement=False,
            key_cert_sign=True,
            crl_sign=True,
            encipher_only=False,
            decipher_only=False
        ),
        critical=True
    )
    builder = builder.add_extension(
        x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
        critical=False
    )
    
    # Self-sign the CA certificate
    ca_cert = builder.sign(ca_key, hashes.SHA384(), default_backend())
    
    # Write files
    cert_path = os.path.join(output_dir, 'ca-cert.pem')
    key_path = os.path.join(output_dir, 'ca-key.pem')
    
    with open(cert_path, 'wb') as f:
        f.write(ca_cert.public_bytes(serialization.Encoding.PEM))
    
    with open(key_path, 'wb') as f:
        f.write(ca_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ))
    
    # Set restrictive permissions on private key
    os.chmod(key_path, 0o600)
    
    # Initialize serial number file
    serial_path = os.path.join(output_dir, 'serial')
    with open(serial_path, 'w') as f:
        f.write('01\n')
    
    return {
        'ca_cert': cert_path,
        'ca_key': key_path,
        'serial': serial_path
    }
