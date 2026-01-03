"""
Certificate Generation and Management Script

Generates CA certificate and device certificates for IPsec authentication.
"""

import os
import sys
import logging
from datetime import datetime

# Add central-management to path
central_mgmt_path = os.path.join(os.path.dirname(__file__), 'central-management')
sys.path.insert(0, central_mgmt_path)

from services.certificate_manager import setup_ca

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def generate_device_certificate(ca_cert, ca_key, common_name, san_entries, validity_days=365, key_size=4096):
    """Generate a device certificate without Flask context."""
    from cryptography import x509
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.backends import default_backend
    from datetime import datetime, timedelta
    from ipaddress import ip_address
    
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
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "DEVICE"),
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
    builder = builder.issuer_name(ca_cert.subject)
    builder = builder.public_key(private_key.public_key())
    builder = builder.serial_number(serial_number)
    builder = builder.not_valid_before(not_before)
    builder = builder.not_valid_after(not_after)
    
    # Add extensions
    builder = builder.add_extension(
        x509.BasicConstraints(ca=False, path_length=None),
        critical=True
    )
    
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
    
    builder = builder.add_extension(
        x509.ExtendedKeyUsage([
            ExtendedKeyUsageOID.CLIENT_AUTH,
            ExtendedKeyUsageOID.SERVER_AUTH,
            x509.ObjectIdentifier("1.3.6.1.5.5.8.2.2"),  # IPSec IKE Intermediate
        ]),
        critical=False
    )
    
    # Add SANs
    san_list = []
    for entry in san_entries:
        if entry.startswith('IP:'):
            san_list.append(x509.IPAddress(ip_address(entry[3:])))
        elif entry.startswith('DNS:'):
            san_list.append(x509.DNSName(entry[4:]))
        else:
            san_list.append(x509.DNSName(entry))
    
    if san_list:
        builder = builder.add_extension(
            x509.SubjectAlternativeName(san_list),
            critical=False
        )
    
    # Sign certificate
    certificate = builder.sign(ca_key, hashes.SHA384(), default_backend())
    
    # Serialize to PEM
    cert_pem = certificate.public_bytes(serialization.Encoding.PEM).decode('utf-8')
    key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    ).decode('utf-8')
    
    # Calculate fingerprints
    sha256_fp = ':'.join(format(b, '02X') for b in certificate.fingerprint(hashes.SHA256()))
    
    return {
        'certificate_pem': cert_pem,
        'private_key_pem': key_pem,
        'serial_number': format(serial_number, 'x'),
        'fingerprint_sha256': sha256_fp
    }


def generate_all_certificates(output_dir: str = None):
    """
    Generate CA certificate and device certificates for all devices.
    
    Args:
        output_dir: Output directory for certificates
    """
    if output_dir is None:
        output_dir = os.path.join(
            os.environ.get('PROGRAMDATA', 'C:\\ProgramData'),
            'UnifiedIPsec',
            'certificates'
        )
    
    os.makedirs(output_dir, exist_ok=True)
    
    # Device list
    devices = [
        {
            'name': 'LAPTOP-M71DA3VK',  # Windows central server
            'ip': '10.221.108.81',
            'os': 'Windows',
            'type': 'server'
        },
        {
            'name': 'CYANIDE902',  # Windows peer
            'ip': '10.221.108.1',
            'os': 'Windows',
            'type': 'client'
        },
        {
            'name': 'Ashishs-MacBook-Air',  # MacOS peer
            'ip': '10.221.108.173',
            'os': 'MacOS',
            'type': 'client'
        },
        {
            'name': 'Linux-Peer',  # Linux peer
            'ip': '10.221.108.85',
            'os': 'Linux',
            'type': 'client'
        }
    ]
    
    try:
        # Step 1: Generate CA certificate
        logger.info("=" * 60)
        logger.info("STEP 1: Generating CA Certificate")
        logger.info("=" * 60)
        
        ca_dir = os.path.join(output_dir, 'ca')
        ca_files = setup_ca(
            common_name="Unified IPsec Solution CA",
            validity_years=10,
            key_size=4096,
            output_dir=ca_dir
        )
        
        logger.info(f"✓ CA certificate generated:")
        logger.info(f"  - Certificate: {ca_files['ca_cert']}")
        logger.info(f"  - Private Key: {ca_files['ca_key']}")
        logger.info(f"  - Serial File: {ca_files['serial']}")
        
        # Step 2: Initialize certificate manager
        logger.info("\n" + "=" * 60)
        logger.info("STEP 2: Initializing Certificate Manager")
        logger.info("=" * 60)
        
        # Note: We're not using the database-dependent CertificateManager
        # Instead, we'll generate certificates directly using cryptography
        logger.info("✓ Certificate manager initialized (standalone mode)")
        
        # Load CA cert and key
        from cryptography import x509
        from cryptography.hazmat.backends import default_backend
        from cryptography.hazmat.primitives import serialization
        
        with open(ca_files['ca_cert'], 'rb') as f:
            ca_cert = x509.load_pem_x509_certificate(f.read(), default_backend())
        
        with open(ca_files['ca_key'], 'rb') as f:
            ca_key = serialization.load_pem_private_key(f.read(), password=None, backend=default_backend())
        
        # Step 3: Generate device certificates
        logger.info("\n" + "=" * 60)
        logger.info("STEP 3: Generating Device Certificates")
        logger.info("=" * 60)
        
        device_certs = []
        
        for device in devices:
            logger.info(f"\nGenerating certificate for: {device['name']}")
            
            # Create device-specific directory
            device_dir = os.path.join(output_dir, device['os'].lower(), device['name'])
            os.makedirs(device_dir, exist_ok=True)
            
            # Generate certificate with SAN
            san = [
                f"DNS:{device['name']}",
                f"IP:{device['ip']}"
            ]
            
            cert_data = generate_device_certificate(
                ca_cert=ca_cert,
                ca_key=ca_key,
                common_name=device['name'],
                san_entries=san,
                validity_days=365,
                key_size=4096
            )
            
            # Save certificate and key to files
            cert_file = os.path.join(device_dir, f"{device['name']}.crt")
            key_file = os.path.join(device_dir, f"{device['name']}.key")
            pfx_file = os.path.join(device_dir, f"{device['name']}.pfx")
            
            with open(cert_file, 'w') as f:
                f.write(cert_data['certificate_pem'])
            
            with open(key_file, 'w') as f:
                f.write(cert_data['private_key_pem'])
            
            # Create PFX for Windows (combine cert + key)
            if device['os'] == 'Windows':
                create_pfx(cert_file, key_file, pfx_file, ca_files['ca_cert'])
            
            device_certs.append({
                'device': device,
                'cert_file': cert_file,
                'key_file': key_file,
                'pfx_file': pfx_file if device['os'] == 'Windows' else None,
                'fingerprint': cert_data['fingerprint_sha256']
            })
            
            logger.info(f"✓ Certificate generated:")
            logger.info(f"  - Device: {device['name']}")
            logger.info(f"  - IP: {device['ip']}")
            logger.info(f"  - OS: {device['os']}")
            logger.info(f"  - Certificate: {cert_file}")
            logger.info(f"  - Private Key: {key_file}")
            if device['os'] == 'Windows':
                logger.info(f"  - PFX: {pfx_file}")
            logger.info(f"  - Fingerprint: {cert_data['fingerprint_sha256']}")
        
        # Step 4: Create installation scripts
        logger.info("\n" + "=" * 60)
        logger.info("STEP 4: Creating Installation Scripts")
        logger.info("=" * 60)
        
        # Windows installation script
        create_windows_install_script(output_dir, device_certs, ca_files)
        
        # Linux installation script
        create_linux_install_script(output_dir, device_certs, ca_files)
        
        # MacOS installation script
        create_macos_install_script(output_dir, device_certs, ca_files)
        
        logger.info("\n" + "=" * 60)
        logger.info("CERTIFICATE GENERATION COMPLETE")
        logger.info("=" * 60)
        logger.info(f"\nAll certificates saved to: {output_dir}")
        logger.info("\nNext steps:")
        logger.info("  1. Copy device certificates to respective machines")
        logger.info("  2. Run installation scripts on each device:")
        logger.info(f"     - Windows: {os.path.join(output_dir, 'install_windows_certs.ps1')}")
        logger.info(f"     - Linux: {os.path.join(output_dir, 'install_linux_certs.sh')}")
        logger.info(f"     - MacOS: {os.path.join(output_dir, 'install_macos_certs.sh')}")
        logger.info("  3. Verify certificates:")
        logger.info("     - Windows: certutil -store My")
        logger.info("     - Linux: ipsec listcerts")
        logger.info("     - MacOS: security find-identity -v")
        
        return device_certs
        
    except Exception as e:
        logger.error(f"Failed to generate certificates: {e}")
        raise


def create_pfx(cert_file: str, key_file: str, pfx_file: str, ca_cert_file: str, password: str = ""):
    """Create PFX file from certificate and private key."""
    try:
        # Use OpenSSL to create PFX
        import subprocess
        
        cmd = [
            'openssl', 'pkcs12', '-export',
            '-out', pfx_file,
            '-inkey', key_file,
            '-in', cert_file,
            '-certfile', ca_cert_file,
            '-passout', f'pass:{password}'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode != 0:
            logger.warning(f"Failed to create PFX: {result.stderr}")
            logger.warning("Install OpenSSL and run manually:")
            logger.warning(f"  openssl pkcs12 -export -out {pfx_file} -inkey {key_file} -in {cert_file} -certfile {ca_cert_file}")
            
    except Exception as e:
        logger.warning(f"Could not create PFX: {e}")


def create_windows_install_script(output_dir: str, device_certs: list, ca_files: dict):
    """Create PowerShell script to install certificates on Windows."""
    script_path = os.path.join(output_dir, 'install_windows_certs.ps1')
    
    script_content = f"""# Windows Certificate Installation Script
# Run as Administrator

Write-Host "Installing Unified IPsec Solution Certificates" -ForegroundColor Green
Write-Host ""

# Import CA certificate to Trusted Root store
Write-Host "Installing CA certificate..."
$caPath = "{ca_files['ca_cert'].replace(os.sep, '/')}"
Import-Certificate -FilePath $caPath -CertStoreLocation Cert:\\LocalMachine\\Root

"""
    
    # Add device certificate installations
    for cert_info in device_certs:
        if cert_info['device']['os'] == 'Windows':
            device_name = cert_info['device']['name']
            pfx_file = cert_info['pfx_file'].replace(os.sep, '/')
            
            script_content += f"""
# Install certificate for {device_name}
Write-Host "Installing certificate for {device_name}..."
$pfxPath = "{pfx_file}"
if (Test-Path $pfxPath) {{
    Import-PfxCertificate -FilePath $pfxPath -CertStoreLocation Cert:\\LocalMachine\\My -Password (ConvertTo-SecureString -String "" -AsPlainText -Force)
}} else {{
    Write-Host "PFX file not found: $pfxPath" -ForegroundColor Yellow
}}

"""
    
    script_content += """
Write-Host ""
Write-Host "Certificate installation complete!" -ForegroundColor Green
Write-Host ""
Write-Host "Verify installation:"
Write-Host "  certutil -store Root"
Write-Host "  certutil -store My"
Write-Host ""
"""
    
    with open(script_path, 'w') as f:
        f.write(script_content)
    
    logger.info(f"✓ Windows installation script created: {script_path}")


def create_linux_install_script(output_dir: str, device_certs: list, ca_files: dict):
    """Create bash script to install certificates on Linux."""
    script_path = os.path.join(output_dir, 'install_linux_certs.sh')
    
    script_content = f"""#!/bin/bash
# Linux Certificate Installation Script
# Run as root

echo "Installing Unified IPsec Solution Certificates"
echo ""

# Create directories
mkdir -p /etc/ipsec.d/cacerts
mkdir -p /etc/ipsec.d/certs
mkdir -p /etc/ipsec.d/private

# Install CA certificate
echo "Installing CA certificate..."
cp "{ca_files['ca_cert']}" /etc/ipsec.d/cacerts/ca-cert.pem
chmod 644 /etc/ipsec.d/cacerts/ca-cert.pem

"""
    
    # Add device certificate installations
    for cert_info in device_certs:
        if cert_info['device']['os'] == 'Linux':
            device_name = cert_info['device']['name']
            cert_file = cert_info['cert_file']
            key_file = cert_info['key_file']
            
            script_content += f"""
# Install certificate for {device_name}
echo "Installing certificate for {device_name}..."
cp "{cert_file}" /etc/ipsec.d/certs/{device_name}.crt
cp "{key_file}" /etc/ipsec.d/private/{device_name}.key
chmod 644 /etc/ipsec.d/certs/{device_name}.crt
chmod 600 /etc/ipsec.d/private/{device_name}.key

"""
    
    script_content += """
echo ""
echo "Certificate installation complete!"
echo ""
echo "Verify installation:"
echo "  ipsec listcerts"
echo "  ipsec listcacerts"
echo ""
"""
    
    with open(script_path, 'w') as f:
        f.write(script_content)
    
    os.chmod(script_path, 0o755)
    logger.info(f"✓ Linux installation script created: {script_path}")


def create_macos_install_script(output_dir: str, device_certs: list, ca_files: dict):
    """Create bash script to install certificates on MacOS."""
    script_path = os.path.join(output_dir, 'install_macos_certs.sh')
    
    script_content = f"""#!/bin/bash
# MacOS Certificate Installation Script
# Run with sudo

echo "Installing Unified IPsec Solution Certificates"
echo ""

# Install CA certificate to System keychain
echo "Installing CA certificate..."
security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain "{ca_files['ca_cert']}"

"""
    
    # Add device certificate installations
    for cert_info in device_certs:
        if cert_info['device']['os'] == 'MacOS':
            device_name = cert_info['device']['name']
            cert_file = cert_info['cert_file']
            key_file = cert_info['key_file']
            
            script_content += f"""
# Install certificate for {device_name}
echo "Installing certificate for {device_name}..."
security import "{cert_file}" -k /Library/Keychains/System.keychain
security import "{key_file}" -k /Library/Keychains/System.keychain -T /usr/bin/codesign -T /usr/bin/security

"""
    
    script_content += """
echo ""
echo "Certificate installation complete!"
echo ""
echo "Verify installation:"
echo "  security find-identity -v"
echo "  security find-certificate -c 'Unified IPsec Solution CA'"
echo ""
"""
    
    with open(script_path, 'w') as f:
        f.write(script_content)
    
    os.chmod(script_path, 0o755)
    logger.info(f"✓ MacOS installation script created: {script_path}")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate IPsec certificates')
    parser.add_argument('--output', '-o', default=None,
                        help='Output directory for certificates')
    
    args = parser.parse_args()
    
    try:
        generate_all_certificates(args.output)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Certificate generation failed: {e}")
        sys.exit(1)
