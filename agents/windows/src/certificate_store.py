"""
Windows Certificate Store Manager

Manages certificates in the Windows Certificate Store for IPsec authentication.
"""

import os
import logging
import subprocess
import tempfile
from typing import Dict, List, Any, Optional
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class CertStoreLocation(Enum):
    """Certificate store locations."""
    LOCAL_MACHINE = 'LocalMachine'
    CURRENT_USER = 'CurrentUser'


class CertStoreName(Enum):
    """Certificate store names."""
    MY = 'My'  # Personal certificates
    ROOT = 'Root'  # Trusted Root CAs
    CA = 'CA'  # Intermediate CAs
    TRUST = 'Trust'  # Enterprise Trust
    DISALLOWED = 'Disallowed'


class WindowsCertificateStore:
    """
    Windows Certificate Store manager.
    
    Manages certificates for IPsec authentication using PowerShell
    and certutil commands.
    """
    
    def __init__(
        self,
        store_location: CertStoreLocation = CertStoreLocation.LOCAL_MACHINE,
        store_name: CertStoreName = CertStoreName.MY
    ):
        """
        Initialize certificate store manager.
        
        Args:
            store_location: Certificate store location
            store_name: Certificate store name
        """
        self.store_location = store_location
        self.store_name = store_name
        self._cert_path = f"Cert:\\{store_location.value}\\{store_name.value}"
    
    def import_certificate(
        self,
        cert_data: str,
        private_key: str = None,
        password: str = None,
        friendly_name: str = None
    ) -> Optional[str]:
        """
        Import certificate into store.
        
        Args:
            cert_data: Certificate in PEM format
            private_key: Private key in PEM format
            password: Password for PFX (if applicable)
            friendly_name: Friendly name for certificate
        
        Returns:
            Certificate thumbprint if successful
        """
        try:
            # If we have a private key, create PFX
            if private_key:
                return self._import_with_key(cert_data, private_key, password, friendly_name)
            else:
                return self._import_cert_only(cert_data, friendly_name)
                
        except Exception as e:
            logger.error(f"Failed to import certificate: {e}")
            return None
    
    def _import_cert_only(self, cert_data: str, friendly_name: str = None) -> Optional[str]:
        """Import certificate without private key."""
        temp_file = None
        try:
            # Write cert to temp file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.cer', delete=False) as f:
                f.write(cert_data)
                temp_file = f.name
            
            # Import using certutil
            result = subprocess.run(
                ['certutil', '-addstore', '-f', self.store_name.value, temp_file],
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.error(f"certutil failed: {result.stderr}")
                return None
            
            # Get thumbprint using PowerShell
            thumbprint = self._get_cert_thumbprint_from_file(temp_file)
            
            if friendly_name and thumbprint:
                self._set_friendly_name(thumbprint, friendly_name)
            
            logger.info(f"Imported certificate: {thumbprint}")
            return thumbprint
            
        finally:
            if temp_file and os.path.exists(temp_file):
                os.remove(temp_file)
    
    def _import_with_key(
        self,
        cert_data: str,
        private_key: str,
        password: str = None,
        friendly_name: str = None
    ) -> Optional[str]:
        """Import certificate with private key as PFX."""
        temp_cert = None
        temp_key = None
        temp_pfx = None
        
        try:
            # Write cert and key to temp files
            with tempfile.NamedTemporaryFile(mode='w', suffix='.crt', delete=False) as f:
                f.write(cert_data)
                temp_cert = f.name
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.key', delete=False) as f:
                f.write(private_key)
                temp_key = f.name
            
            temp_pfx = tempfile.mktemp(suffix='.pfx')
            pfx_password = password or 'temp_password'
            
            # Create PFX using openssl (if available) or PowerShell
            success = self._create_pfx(temp_cert, temp_key, temp_pfx, pfx_password)
            
            if not success:
                logger.error("Failed to create PFX")
                return None
            
            # Import PFX
            thumbprint = self._import_pfx(temp_pfx, pfx_password, friendly_name)
            
            logger.info(f"Imported certificate with key: {thumbprint}")
            return thumbprint
            
        finally:
            for f in [temp_cert, temp_key, temp_pfx]:
                if f and os.path.exists(f):
                    os.remove(f)
    
    def _create_pfx(
        self,
        cert_file: str,
        key_file: str,
        pfx_file: str,
        password: str
    ) -> bool:
        """Create PFX from certificate and key."""
        try:
            # Try openssl first
            result = subprocess.run(
                [
                    'openssl', 'pkcs12', '-export',
                    '-out', pfx_file,
                    '-inkey', key_file,
                    '-in', cert_file,
                    '-passout', f'pass:{password}'
                ],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return True
                
        except FileNotFoundError:
            pass
        
        # Fallback to PowerShell
        try:
            ps_script = f'''
            $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("{cert_file}")
            $key = [System.IO.File]::ReadAllText("{key_file}")
            # Note: Full PFX creation requires more complex handling
            '''
            # This is simplified - in production would need full implementation
            logger.warning("OpenSSL not available, PFX creation may fail")
            return False
            
        except Exception as e:
            logger.error(f"Failed to create PFX: {e}")
            return False
    
    def _import_pfx(
        self,
        pfx_file: str,
        password: str,
        friendly_name: str = None
    ) -> Optional[str]:
        """Import PFX file."""
        try:
            # PowerShell import
            ps_script = f'''
            $password = ConvertTo-SecureString -String "{password}" -Force -AsPlainText
            $cert = Import-PfxCertificate -FilePath "{pfx_file}" -CertStoreLocation "{self._cert_path}" -Password $password
            $cert.Thumbprint
            '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.error(f"PFX import failed: {result.stderr}")
                return None
            
            thumbprint = result.stdout.strip()
            
            if friendly_name and thumbprint:
                self._set_friendly_name(thumbprint, friendly_name)
            
            return thumbprint
            
        except Exception as e:
            logger.error(f"Failed to import PFX: {e}")
            return None
    
    def _get_cert_thumbprint_from_file(self, cert_file: str) -> Optional[str]:
        """Get certificate thumbprint from file."""
        try:
            ps_script = f'''
            $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("{cert_file}")
            $cert.Thumbprint
            '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return result.stdout.strip()
                
        except Exception as e:
            logger.error(f"Failed to get thumbprint: {e}")
        
        return None
    
    def _set_friendly_name(self, thumbprint: str, friendly_name: str):
        """Set friendly name for certificate."""
        try:
            ps_script = f'''
            $cert = Get-ChildItem -Path "{self._cert_path}\\{thumbprint}"
            $cert.FriendlyName = "{friendly_name}"
            '''
            
            subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
        except Exception as e:
            logger.warning(f"Failed to set friendly name: {e}")
    
    def remove_certificate(self, thumbprint: str) -> bool:
        """
        Remove certificate from store.
        
        Args:
            thumbprint: Certificate thumbprint
        
        Returns:
            True if successful
        """
        try:
            ps_script = f'''
            Remove-Item -Path "{self._cert_path}\\{thumbprint}" -Force
            '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                logger.info(f"Removed certificate: {thumbprint}")
                return True
            else:
                logger.error(f"Failed to remove certificate: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to remove certificate: {e}")
            return False
    
    def get_certificate(self, thumbprint: str) -> Optional[Dict[str, Any]]:
        """
        Get certificate details.
        
        Args:
            thumbprint: Certificate thumbprint
        
        Returns:
            Certificate details dictionary
        """
        try:
            ps_script = f'''
            $cert = Get-ChildItem -Path "{self._cert_path}\\{thumbprint}"
            if ($cert) {{
                @{{
                    Thumbprint = $cert.Thumbprint
                    Subject = $cert.Subject
                    Issuer = $cert.Issuer
                    NotBefore = $cert.NotBefore.ToString("o")
                    NotAfter = $cert.NotAfter.ToString("o")
                    FriendlyName = $cert.FriendlyName
                    HasPrivateKey = $cert.HasPrivateKey
                    SerialNumber = $cert.SerialNumber
                }} | ConvertTo-Json
            }}
            '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0 and result.stdout.strip():
                import json
                return json.loads(result.stdout)
                
        except Exception as e:
            logger.error(f"Failed to get certificate: {e}")
        
        return None
    
    def list_certificates(
        self,
        subject_filter: str = None,
        valid_only: bool = True
    ) -> List[Dict[str, Any]]:
        """
        List certificates in store.
        
        Args:
            subject_filter: Filter by subject (partial match)
            valid_only: Only return currently valid certificates
        
        Returns:
            List of certificate details
        """
        try:
            filter_clause = ''
            if subject_filter:
                filter_clause = f'| Where-Object {{ $_.Subject -like "*{subject_filter}*" }}'
            if valid_only:
                filter_clause += '| Where-Object { $_.NotAfter -gt (Get-Date) }'
            
            ps_script = f'''
            Get-ChildItem -Path "{self._cert_path}" {filter_clause} | ForEach-Object {{
                @{{
                    Thumbprint = $_.Thumbprint
                    Subject = $_.Subject
                    Issuer = $_.Issuer
                    NotBefore = $_.NotBefore.ToString("o")
                    NotAfter = $_.NotAfter.ToString("o")
                    FriendlyName = $_.FriendlyName
                    HasPrivateKey = $_.HasPrivateKey
                }}
            }} | ConvertTo-Json -AsArray
            '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0 and result.stdout.strip():
                import json
                certs = json.loads(result.stdout)
                return certs if isinstance(certs, list) else [certs]
                
        except Exception as e:
            logger.error(f"Failed to list certificates: {e}")
        
        return []
    
    def find_certificate_by_cn(self, common_name: str) -> Optional[Dict[str, Any]]:
        """
        Find certificate by Common Name.
        
        Args:
            common_name: Certificate Common Name
        
        Returns:
            Certificate details if found
        """
        certs = self.list_certificates(subject_filter=f"CN={common_name}")
        return certs[0] if certs else None
    
    def import_ca_certificate(self, cert_data: str) -> Optional[str]:
        """
        Import CA certificate to Root store.
        
        Args:
            cert_data: CA certificate in PEM format
        
        Returns:
            Certificate thumbprint if successful
        """
        # Temporarily change store for CA import
        original_name = self.store_name
        self.store_name = CertStoreName.ROOT
        
        try:
            return self.import_certificate(cert_data, friendly_name="IPsec CA")
        finally:
            self.store_name = original_name
    
    def export_certificate(
        self,
        thumbprint: str,
        include_private_key: bool = False,
        password: str = None
    ) -> Optional[str]:
        """
        Export certificate from store.
        
        Args:
            thumbprint: Certificate thumbprint
            include_private_key: Include private key in export
            password: Password for PFX export
        
        Returns:
            Certificate data (PEM or base64 PFX)
        """
        try:
            if include_private_key:
                # Export as PFX
                password = password or 'export_password'
                ps_script = f'''
                $cert = Get-ChildItem -Path "{self._cert_path}\\{thumbprint}"
                $password = ConvertTo-SecureString -String "{password}" -Force -AsPlainText
                $bytes = $cert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Pfx, $password)
                [Convert]::ToBase64String($bytes)
                '''
            else:
                # Export as DER then convert to PEM
                ps_script = f'''
                $cert = Get-ChildItem -Path "{self._cert_path}\\{thumbprint}"
                $bytes = $cert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert)
                $base64 = [Convert]::ToBase64String($bytes)
                "-----BEGIN CERTIFICATE-----"
                $base64 -replace '(.{{64}})', "`$1`n"
                "-----END CERTIFICATE-----"
                '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return result.stdout.strip()
                
        except Exception as e:
            logger.error(f"Failed to export certificate: {e}")
        
        return None
    
    def verify_certificate_chain(self, thumbprint: str) -> bool:
        """
        Verify certificate chain.
        
        Args:
            thumbprint: Certificate thumbprint
        
        Returns:
            True if chain is valid
        """
        try:
            ps_script = f'''
            $cert = Get-ChildItem -Path "{self._cert_path}\\{thumbprint}"
            $chain = New-Object System.Security.Cryptography.X509Certificates.X509Chain
            $chain.Build($cert)
            $chain.ChainStatus.Count -eq 0
            '''
            
            result = subprocess.run(
                ['powershell', '-Command', ps_script],
                capture_output=True,
                text=True
            )
            
            return result.returncode == 0 and result.stdout.strip().lower() == 'true'
            
        except Exception as e:
            logger.error(f"Failed to verify chain: {e}")
            return False
