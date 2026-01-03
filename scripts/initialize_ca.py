#!/usr/bin/env python3
"""
Initialize Certificate Authority for IPsec Solution

This script creates the CA certificate and key infrastructure
required for certificate-based IPsec authentication.
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from ipaddress import ip_address

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'central-management'))

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend


def generate_ca_certificate(
    common_name: str = "Unified IPsec CA",
    organization: str = "Unified IPsec Solution",
    country: str = "IN",
    state: str = "Delhi",
    validity_days: int = 3650,
    key_size: int = 4096
):
    """
    Generate root CA certificate and private key.
    
    Args:
        common_name: CA common name
        organization: Organization name
        country: Country code
        state: State/Province
        validity_days: Certificate validity in days
        key_size: RSA key size
    
    Returns:
        Tuple of (certificate, private_key)
    """
    print(f"Generating CA private key ({key_size} bits)...")
    
    # Generate private key
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=key_size,
        backend=default_backend()
    )
    
    print("Creating CA certificate...")
    
    # Build subject
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, country),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, state),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, organization),
        x509.NameAttribute(NameOID.COMMON_NAME, common_name),
    ])
    
    # Calculate validity
    not_before = datetime.utcnow()
    not_after = not_before + timedelta(days=validity_days)
    
    # Build certificate
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        issuer
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        not_before
    ).not_valid_after(
        not_after
    ).add_extension(
        x509.BasicConstraints(ca=True, path_length=0),
        critical=True,
    ).add_extension(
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
        critical=True,
    ).add_extension(
        x509.SubjectKeyIdentifier.from_public_key(private_key.public_key()),
        critical=False,
    ).sign(private_key, hashes.SHA384(), default_backend())
    
    print(f"✓ CA certificate generated")
    print(f"  Serial: {cert.serial_number:x}")
    print(f"  Valid from: {not_before.isoformat()}")
    print(f"  Valid until: {not_after.isoformat()}")
    
    return cert, private_key


def save_ca_files(cert, private_key, output_dir: Path):
    """
    Save CA certificate and private key to files.
    
    Args:
        cert: Certificate object
        private_key: Private key object
        output_dir: Output directory path
    """
    # Create directory structure
    ca_dir = output_dir / 'ca'
    crl_dir = output_dir / 'crl'
    
    ca_dir.mkdir(parents=True, exist_ok=True)
    crl_dir.mkdir(parents=True, exist_ok=True)
    
    # Paths
    cert_path = ca_dir / 'ca-cert.pem'
    key_path = ca_dir / 'ca-key.pem'
    
    print(f"\nSaving CA files to: {output_dir}")
    
    # Save certificate
    with open(cert_path, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    print(f"✓ Certificate: {cert_path}")
    
    # Save private key (unencrypted - secure this in production!)
    with open(key_path, 'wb') as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ))
    
    # Set restrictive permissions on private key
    os.chmod(key_path, 0o600)
    print(f"✓ Private key: {key_path} (permissions: 0600)")
    
    # Create initial empty CRL
    crl_path = crl_dir / 'ca-crl.pem'
    crl = x509.CertificateRevocationListBuilder().issuer_name(
        cert.subject
    ).last_update(
        datetime.utcnow()
    ).next_update(
        datetime.utcnow() + timedelta(days=30)
    ).sign(private_key, hashes.SHA384(), default_backend())
    
    with open(crl_path, 'wb') as f:
        f.write(crl.public_bytes(serialization.Encoding.PEM))
    print(f"✓ Empty CRL: {crl_path}")
    
    return cert_path, key_path


def generate_initial_server_cert(ca_cert, ca_key, output_dir: Path):
    """
    Generate initial server certificate for central management.
    
    Args:
        ca_cert: CA certificate
        ca_key: CA private key
        output_dir: Output directory
    """
    print("\nGenerating server certificate...")
    
    # Generate private key
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    
    # Build subject
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Delhi"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Unified IPsec Solution"),
        x509.NameAttribute(NameOID.COMMON_NAME, "ipsec-server"),
    ])
    
    # Calculate validity
    not_before = datetime.utcnow()
    not_after = not_before + timedelta(days=365)
    
    # Build certificate
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        ca_cert.subject
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        not_before
    ).not_valid_after(
        not_after
    ).add_extension(
        x509.BasicConstraints(ca=False, path_length=None),
        critical=True,
    ).add_extension(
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
        critical=True,
    ).add_extension(
        x509.ExtendedKeyUsage([
            ExtendedKeyUsageOID.SERVER_AUTH,
        ]),
        critical=False,
    ).add_extension(
        x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.DNSName("ipsec-server"),
            x509.IPAddress(ip_address("127.0.0.1")),
        ]),
        critical=False,
    ).sign(ca_key, hashes.SHA384(), default_backend())
    
    # Save files
    cert_path = output_dir.parent / 'server-cert.pem'
    key_path = output_dir.parent / 'server-key.pem'
    
    with open(cert_path, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    
    with open(key_path, 'wb') as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ))
    
    os.chmod(key_path, 0o600)
    
    print(f"✓ Server certificate: {cert_path}")
    print(f"✓ Server key: {key_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Initialize CA infrastructure for Unified IPsec Solution'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='/etc/ipsec/pki',
        help='Output directory for CA files (default: /etc/ipsec/pki)'
    )
    parser.add_argument(
        '--common-name',
        type=str,
        default='Unified IPsec CA',
        help='CA common name'
    )
    parser.add_argument(
        '--organization',
        type=str,
        default='Unified IPsec Solution',
        help='Organization name'
    )
    parser.add_argument(
        '--validity-days',
        type=int,
        default=3650,
        help='CA certificate validity in days (default: 3650 / 10 years)'
    )
    parser.add_argument(
        '--key-size',
        type=int,
        default=4096,
        choices=[2048, 4096],
        help='RSA key size (default: 4096)'
    )
    parser.add_argument(
        '--generate-server-cert',
        action='store_true',
        help='Also generate server certificate for central management'
    )
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    
    print("=" * 60)
    print("Unified IPsec Solution - CA Initialization")
    print("=" * 60)
    print(f"\nConfiguration:")
    print(f"  Common Name: {args.common_name}")
    print(f"  Organization: {args.organization}")
    print(f"  Validity: {args.validity_days} days")
    print(f"  Key Size: {args.key_size} bits")
    print(f"  Output Dir: {output_dir}")
    print()
    
    # Check if CA already exists
    ca_cert_path = output_dir / 'ca' / 'ca-cert.pem'
    if ca_cert_path.exists():
        response = input(f"⚠ CA certificate already exists at {ca_cert_path}\n"
                        "Do you want to overwrite it? (yes/no): ")
        if response.lower() != 'yes':
            print("Aborted.")
            return 1
        print()
    
    try:
        # Generate CA
        ca_cert, ca_key = generate_ca_certificate(
            common_name=args.common_name,
            organization=args.organization,
            validity_days=args.validity_days,
            key_size=args.key_size
        )
        
        # Save files
        cert_path, key_path = save_ca_files(ca_cert, ca_key, output_dir)
        
        # Generate server certificate if requested
        if args.generate_server_cert:
            generate_initial_server_cert(ca_cert, ca_key, output_dir)
        
        print("\n" + "=" * 60)
        print("✓ CA initialization complete!")
        print("=" * 60)
        print("\nNext steps:")
        print("1. Update central-management/config.yaml with these paths:")
        print(f"   pki:")
        print(f"     ca_cert: {cert_path}")
        print(f"     ca_key: {key_path}")
        print("2. Secure the private key with appropriate permissions")
        print("3. Start generating device certificates via API")
        print()
        
        return 0
        
    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
