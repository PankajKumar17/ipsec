"""
macOS Network Extension Manager
Manages VPN configurations using macOS NetworkExtension framework
"""

import subprocess
import json
import logging
import plistlib
import tempfile
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class VPNProtocol(Enum):
    """VPN Protocol types."""
    IKEV2 = "IKEv2"
    IPSEC = "IPSec"
    L2TP = "L2TP"


class AuthMethod(Enum):
    """Authentication methods."""
    CERTIFICATE = "Certificate"
    SHARED_SECRET = "SharedSecret"
    EAP = "EAP"


@dataclass
class VPNConfiguration:
    """VPN configuration for NetworkExtension."""
    name: str
    server: str
    remote_id: str
    local_id: Optional[str] = None
    protocol: VPNProtocol = VPNProtocol.IKEV2
    auth_method: AuthMethod = AuthMethod.CERTIFICATE
    
    # Certificate authentication
    certificate_cn: Optional[str] = None
    ca_certificate_cn: Optional[str] = None
    
    # Shared secret authentication
    shared_secret: Optional[str] = None
    
    # IKEv2 specific
    ike_sa_encryption: str = "AES-256"
    ike_sa_integrity: str = "SHA2-256"
    ike_sa_dh_group: int = 14
    child_sa_encryption: str = "AES-256"
    child_sa_integrity: str = "SHA2-256"
    child_sa_dh_group: int = 14
    
    # Traffic selectors
    remote_subnets: List[str] = field(default_factory=list)
    local_subnets: List[str] = field(default_factory=list)
    
    # Options
    disconnect_on_sleep: bool = False
    send_all_traffic: bool = False
    enable_dead_peer_detection: bool = True
    nat_keepalive: int = 20
    
    # On-demand rules
    on_demand_enabled: bool = False
    on_demand_rules: List[Dict] = field(default_factory=list)


class NetworkExtensionManager:
    """
    Manages VPN configurations using macOS NetworkExtension framework.
    Uses scutil and configuration profiles for VPN management.
    """
    
    # Configuration profile paths
    PROFILES_PATH = Path("/Library/Preferences/SystemConfiguration/")
    PLIST_PATH = Path("/Library/Preferences/SystemConfiguration/preferences.plist")
    
    def __init__(self):
        """Initialize NetworkExtension manager."""
        self._check_privileges()
    
    def _check_privileges(self) -> None:
        """Check if running with required privileges."""
        if os.geteuid() != 0:
            logger.warning("Not running as root - some operations may fail")
    
    def _run_command(
        self,
        cmd: List[str],
        input_data: Optional[str] = None
    ) -> subprocess.CompletedProcess:
        """
        Run shell command.
        
        Args:
            cmd: Command and arguments
            input_data: Optional input data
            
        Returns:
            Command result
        """
        logger.debug(f"Running: {' '.join(cmd)}")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            input=input_data
        )
        
        if result.returncode != 0:
            logger.error(f"Command failed: {result.stderr}")
        
        return result
    
    def create_vpn_configuration(
        self,
        config: VPNConfiguration
    ) -> bool:
        """
        Create VPN configuration.
        
        Args:
            config: VPN configuration
            
        Returns:
            True if successful
        """
        try:
            if config.protocol == VPNProtocol.IKEV2:
                return self._create_ikev2_config(config)
            elif config.protocol == VPNProtocol.IPSEC:
                return self._create_ipsec_config(config)
            else:
                logger.error(f"Unsupported protocol: {config.protocol}")
                return False
        except Exception as e:
            logger.error(f"Failed to create VPN configuration: {e}")
            return False
    
    def _create_ikev2_config(self, config: VPNConfiguration) -> bool:
        """Create IKEv2 VPN configuration."""
        # Build configuration profile
        profile = self._build_configuration_profile(config)
        
        # Install profile
        return self._install_profile(profile, config.name)
    
    def _create_ipsec_config(self, config: VPNConfiguration) -> bool:
        """Create IPSec VPN configuration."""
        # Build configuration profile for IPSec
        profile = self._build_ipsec_profile(config)
        return self._install_profile(profile, config.name)
    
    def _build_configuration_profile(
        self,
        config: VPNConfiguration
    ) -> Dict[str, Any]:
        """Build macOS configuration profile for IKEv2."""
        
        # IKEv2 payload
        ikev2_payload = {
            "PayloadType": "com.apple.vpn.managed",
            "PayloadUUID": self._generate_uuid(),
            "PayloadIdentifier": f"com.ipsec.agent.vpn.{config.name}",
            "PayloadVersion": 1,
            "PayloadDisplayName": config.name,
            "VPNType": "IKEv2",
            "VPNSubType": "",
            "UserDefinedName": config.name,
            
            # Server settings
            "IKEv2": {
                "RemoteAddress": config.server,
                "RemoteIdentifier": config.remote_id,
                "LocalIdentifier": config.local_id or "",
                
                # Authentication
                "AuthenticationMethod": config.auth_method.value,
                
                # IKE SA parameters
                "IKESecurityAssociationParameters": {
                    "EncryptionAlgorithm": self._map_encryption(config.ike_sa_encryption),
                    "IntegrityAlgorithm": self._map_integrity(config.ike_sa_integrity),
                    "DiffieHellmanGroup": config.ike_sa_dh_group
                },
                
                # Child SA parameters
                "ChildSecurityAssociationParameters": {
                    "EncryptionAlgorithm": self._map_encryption(config.child_sa_encryption),
                    "IntegrityAlgorithm": self._map_integrity(config.child_sa_integrity),
                    "DiffieHellmanGroup": config.child_sa_dh_group
                },
                
                # Options
                "DisconnectOnIdle": 0,
                "DisconnectOnIdleTimer": 0,
                "NATKeepAliveInterval": config.nat_keepalive,
                "EnablePFS": 1,
                "EnableCertificateRevocationCheck": 0,
                "UseConfigurationAttributeInternalIPSubnet": 0,
                "DeadPeerDetectionRate": 1 if config.enable_dead_peer_detection else 0
            }
        }
        
        # Add certificate settings
        if config.auth_method == AuthMethod.CERTIFICATE:
            ikev2_payload["IKEv2"]["PayloadCertificateUUID"] = ""  # Link to cert payload
            if config.certificate_cn:
                ikev2_payload["IKEv2"]["CertificateType"] = "RSA"
        
        # Add shared secret
        if config.auth_method == AuthMethod.SHARED_SECRET:
            ikev2_payload["IKEv2"]["SharedSecret"] = config.shared_secret or ""
        
        # Traffic selectors
        if config.remote_subnets:
            ikev2_payload["IKEv2"]["ServerAddressRanges"] = [
                {"Address": subnet.split("/")[0], "PrefixLength": int(subnet.split("/")[1])}
                for subnet in config.remote_subnets
            ]
        
        # On-demand rules
        if config.on_demand_enabled and config.on_demand_rules:
            ikev2_payload["OnDemandEnabled"] = 1
            ikev2_payload["OnDemandRules"] = config.on_demand_rules
        
        # Build full profile
        profile = {
            "PayloadType": "Configuration",
            "PayloadUUID": self._generate_uuid(),
            "PayloadIdentifier": f"com.ipsec.agent.profile.{config.name}",
            "PayloadVersion": 1,
            "PayloadDisplayName": f"IPsec VPN - {config.name}",
            "PayloadDescription": "VPN configuration for IPsec solution",
            "PayloadOrganization": "IPsec Management",
            "PayloadRemovalDisallowed": False,
            "PayloadContent": [ikev2_payload]
        }
        
        return profile
    
    def _build_ipsec_profile(
        self,
        config: VPNConfiguration
    ) -> Dict[str, Any]:
        """Build macOS configuration profile for native IPSec."""
        
        ipsec_payload = {
            "PayloadType": "com.apple.vpn.managed",
            "PayloadUUID": self._generate_uuid(),
            "PayloadIdentifier": f"com.ipsec.agent.vpn.{config.name}",
            "PayloadVersion": 1,
            "PayloadDisplayName": config.name,
            "VPNType": "IPSec",
            "UserDefinedName": config.name,
            
            "IPSec": {
                "RemoteAddress": config.server,
                "AuthenticationMethod": config.auth_method.value,
                "XAuthEnabled": 0,
                "OnDemandEnabled": 1 if config.on_demand_enabled else 0
            }
        }
        
        # Add authentication details
        if config.auth_method == AuthMethod.SHARED_SECRET:
            ipsec_payload["IPSec"]["SharedSecret"] = config.shared_secret or ""
        elif config.auth_method == AuthMethod.CERTIFICATE:
            ipsec_payload["IPSec"]["PayloadCertificateUUID"] = ""
        
        profile = {
            "PayloadType": "Configuration",
            "PayloadUUID": self._generate_uuid(),
            "PayloadIdentifier": f"com.ipsec.agent.profile.{config.name}",
            "PayloadVersion": 1,
            "PayloadDisplayName": f"IPsec VPN - {config.name}",
            "PayloadContent": [ipsec_payload]
        }
        
        return profile
    
    def _map_encryption(self, algorithm: str) -> int:
        """Map encryption algorithm to macOS constant."""
        mapping = {
            "AES-256": 14,  # kSecVPNIKEv2EncryptionAlgorithmAES256
            "AES-128": 13,  # kSecVPNIKEv2EncryptionAlgorithmAES128
            "3DES": 12,     # kSecVPNIKEv2EncryptionAlgorithm3DES
            "AES-256-GCM": 18,
            "CHACHA20-POLY1305": 19
        }
        return mapping.get(algorithm, 14)
    
    def _map_integrity(self, algorithm: str) -> int:
        """Map integrity algorithm to macOS constant."""
        mapping = {
            "SHA2-256": 5,   # kSecVPNIKEv2IntegrityAlgorithmSHA256
            "SHA2-384": 6,   # kSecVPNIKEv2IntegrityAlgorithmSHA384
            "SHA2-512": 7,   # kSecVPNIKEv2IntegrityAlgorithmSHA512
            "SHA1": 2,       # kSecVPNIKEv2IntegrityAlgorithmSHA1_96
        }
        return mapping.get(algorithm, 5)
    
    def _generate_uuid(self) -> str:
        """Generate UUID for profile."""
        import uuid
        return str(uuid.uuid4()).upper()
    
    def _install_profile(
        self,
        profile: Dict[str, Any],
        name: str
    ) -> bool:
        """
        Install configuration profile.
        
        Args:
            profile: Profile dictionary
            name: Profile name
            
        Returns:
            True if successful
        """
        # Write profile to temp file
        with tempfile.NamedTemporaryFile(
            suffix='.mobileconfig',
            delete=False
        ) as f:
            plistlib.dump(profile, f)
            profile_path = f.name
        
        try:
            # Install using profiles command
            result = self._run_command([
                "profiles",
                "-I",
                "-F", profile_path
            ])
            
            if result.returncode == 0:
                logger.info(f"VPN profile installed: {name}")
                return True
            else:
                logger.error(f"Failed to install profile: {result.stderr}")
                return False
        finally:
            os.unlink(profile_path)
    
    def remove_vpn_configuration(self, name: str) -> bool:
        """
        Remove VPN configuration.
        
        Args:
            name: Configuration name
            
        Returns:
            True if successful
        """
        # Find profile identifier
        identifier = f"com.ipsec.agent.profile.{name}"
        
        result = self._run_command([
            "profiles",
            "-R",
            "-p", identifier
        ])
        
        if result.returncode == 0:
            logger.info(f"VPN profile removed: {name}")
            return True
        else:
            logger.error(f"Failed to remove profile: {result.stderr}")
            return False
    
    def list_vpn_configurations(self) -> List[Dict[str, Any]]:
        """
        List installed VPN configurations.
        
        Returns:
            List of VPN configurations
        """
        result = self._run_command([
            "profiles",
            "-L",
            "-o", "stdout-xml"
        ])
        
        if result.returncode != 0:
            return []
        
        try:
            profiles_data = plistlib.loads(result.stdout.encode())
            
            vpn_configs = []
            for profile in profiles_data.get("_computerlevel", []):
                if "com.apple.vpn" in str(profile.get("ProfileItems", [])):
                    vpn_configs.append({
                        "name": profile.get("ProfileDisplayName", ""),
                        "identifier": profile.get("ProfileIdentifier", ""),
                        "organization": profile.get("ProfileOrganization", ""),
                        "installed": profile.get("ProfileInstallDate", "")
                    })
            
            return vpn_configs
        except Exception as e:
            logger.error(f"Failed to parse profiles: {e}")
            return []
    
    def connect_vpn(self, name: str) -> bool:
        """
        Connect to VPN.
        
        Args:
            name: VPN configuration name
            
        Returns:
            True if connection initiated
        """
        # Use scutil to connect
        script = f'''
        d.init
        d.add VPN:Service "{name}"
        d.add VPN:Command "connect"
        '''
        
        result = self._run_command(
            ["scutil"],
            input_data=script
        )
        
        if result.returncode == 0:
            logger.info(f"VPN connection initiated: {name}")
            return True
        
        # Alternative: Use networksetup
        result = self._run_command([
            "networksetup",
            "-connectpppoeservice",
            name
        ])
        
        return result.returncode == 0
    
    def disconnect_vpn(self, name: str) -> bool:
        """
        Disconnect VPN.
        
        Args:
            name: VPN configuration name
            
        Returns:
            True if disconnection initiated
        """
        result = self._run_command([
            "networksetup",
            "-disconnectpppoeservice",
            name
        ])
        
        return result.returncode == 0
    
    def get_vpn_status(self, name: str) -> Dict[str, Any]:
        """
        Get VPN connection status.
        
        Args:
            name: VPN configuration name
            
        Returns:
            Status information
        """
        result = self._run_command([
            "scutil",
            "--nc", "status",
            name
        ])
        
        status = {
            "name": name,
            "connected": False,
            "status": "Unknown",
            "server": "",
            "duration": ""
        }
        
        if result.returncode == 0:
            output = result.stdout
            
            if "Connected" in output:
                status["connected"] = True
                status["status"] = "Connected"
            elif "Disconnected" in output:
                status["status"] = "Disconnected"
            elif "Connecting" in output:
                status["status"] = "Connecting"
        
        return status
    
    def create_on_demand_rules(
        self,
        always_connect_domains: List[str] = None,
        never_connect_domains: List[str] = None,
        connect_if_needed_domains: List[str] = None
    ) -> List[Dict]:
        """
        Create on-demand connection rules.
        
        Args:
            always_connect_domains: Domains that always trigger VPN
            never_connect_domains: Domains that never trigger VPN
            connect_if_needed_domains: Domains that connect if needed
            
        Returns:
            List of on-demand rules
        """
        rules = []
        
        if always_connect_domains:
            rules.append({
                "Action": "Connect",
                "DNSDomainMatch": always_connect_domains
            })
        
        if never_connect_domains:
            rules.append({
                "Action": "Disconnect",
                "DNSDomainMatch": never_connect_domains
            })
        
        if connect_if_needed_domains:
            rules.append({
                "Action": "EvaluateConnection",
                "ActionParameters": [
                    {
                        "Domains": connect_if_needed_domains,
                        "DomainAction": "ConnectIfNeeded"
                    }
                ]
            })
        
        # Default rule
        rules.append({
            "Action": "Ignore"
        })
        
        return rules


def main():
    """Test NetworkExtension manager."""
    logging.basicConfig(level=logging.DEBUG)
    
    manager = NetworkExtensionManager()
    
    # List VPN configurations
    configs = manager.list_vpn_configurations()
    print(f"Found {len(configs)} VPN configurations")
    for config in configs:
        print(f"  - {config['name']}: {config['identifier']}")


if __name__ == "__main__":
    main()
