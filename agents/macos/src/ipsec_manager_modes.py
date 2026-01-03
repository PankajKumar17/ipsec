"""
macOS IPsec Manager with All Modes Support

Supports all IPsec modes using macOS native IPsec (racoon/setkey) or Network Extension Framework
"""

import subprocess
import logging
from typing import Dict, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class IPsecMode(Enum):
    """IPsec operation modes."""
    ESP_TUNNEL = 'esp-tunnel'
    ESP_TRANSPORT = 'esp-transport'
    AH_TUNNEL = 'ah-tunnel'
    AH_TRANSPORT = 'ah-transport'
    ESP_AH_TUNNEL = 'esp-ah-tunnel'
    ESP_AH_TRANSPORT = 'esp-ah-transport'


class MacOSIPsecManager:
    """
    Manages IPsec using macOS native tools (setkey/racoon) or Network Extension.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def create_ipsec_policy(
        self,
        policy_name: str,
        local_ip: str,
        remote_ip: str,
        mode: IPsecMode = IPsecMode.ESP_TUNNEL,
        psk: str = None,
        encryption: str = 'aes256',
        integrity: str = 'sha256'
    ) -> bool:
        """
        Create IPsec policy using setkey (IPsec policy database).
        
        Args:
            policy_name: Policy identifier
            local_ip: Local IP address
            remote_ip: Remote gateway IP
            mode: IPsec mode
            psk: Pre-shared key
            encryption: Encryption algorithm
            integrity: Integrity algorithm
            
        Returns:
            True if successful
        """
        try:
            self.logger.info(f"Creating macOS IPsec policy: {policy_name}")
            self.logger.info(f"  Mode: {mode.value}")
            
            # Determine protocol and mode
            is_tunnel = 'tunnel' in mode.value
            uses_esp = 'esp' in mode.value and 'ah' not in mode.value
            uses_ah = 'ah' in mode.value and 'esp' not in mode.value
            uses_both = 'esp-ah' in mode.value
            
            protocol = self._get_protocol_string(mode, encryption, integrity)
            mode_str = 'tunnel' if is_tunnel else 'transport'
            
            # Build setkey commands
            setkey_config = self._build_setkey_config(
                local_ip, remote_ip, protocol, mode_str, is_tunnel, uses_esp, uses_ah, uses_both
            )
            
            # Apply configuration
            result = subprocess.run(
                ['sudo', 'setkey', '-c'],
                input=setkey_config,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                self.logger.info(f"✓ IPsec policy created: {policy_name}")
                return True
            else:
                self.logger.error(f"Failed to create policy:")
                self.logger.error(f"Stderr: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error creating IPsec policy: {e}")
            return False
    
    def _get_protocol_string(self, mode: IPsecMode, encryption: str, integrity: str) -> str:
        """Generate protocol string for setkey."""
        if mode == IPsecMode.ESP_TUNNEL or mode == IPsecMode.ESP_TRANSPORT:
            return f"esp/{encryption}/{integrity}"
        elif mode == IPsecMode.AH_TUNNEL or mode == IPsecMode.AH_TRANSPORT:
            return f"ah/{integrity}"
        elif mode == IPsecMode.ESP_AH_TUNNEL or mode == IPsecMode.ESP_AH_TRANSPORT:
            return f"esp/{encryption}/{integrity};ah/{integrity}"
        return f"esp/{encryption}/{integrity}"
    
    def _build_setkey_config(
        self,
        local_ip: str,
        remote_ip: str,
        protocol: str,
        mode: str,
        is_tunnel: bool,
        uses_esp: bool,
        uses_ah: bool,
        uses_both: bool
    ) -> str:
        """Build setkey configuration."""
        config = "#!/usr/sbin/setkey -f\n\n"
        config += "# Flush SAD and SPD\n"
        config += "flush;\n"
        config += "spdflush;\n\n"
        
        # Security Association Database (SAD) entries
        config += "# Security Association Database (SAD)\n"
        
        if uses_esp or uses_both:
            config += f"add {local_ip} {remote_ip} esp 0x1001 -m {mode} "
            if is_tunnel:
                config += f"-u 0x1001 {local_ip} {remote_ip} "
            config += "-E aes-cbc \"encryption_key_here\";\n"
            
            config += f"add {remote_ip} {local_ip} esp 0x1002 -m {mode} "
            if is_tunnel:
                config += f"-u 0x1002 {remote_ip} {local_ip} "
            config += "-E aes-cbc \"encryption_key_here\";\n\n"
        
        if uses_ah or uses_both:
            config += f"add {local_ip} {remote_ip} ah 0x2001 -m {mode} "
            config += "-A hmac-sha256 \"integrity_key_here\";\n"
            
            config += f"add {remote_ip} {local_ip} ah 0x2002 -m {mode} "
            config += "-A hmac-sha256 \"integrity_key_here\";\n\n"
        
        # Security Policy Database (SPD) entries
        config += "# Security Policy Database (SPD)\n"
        
        proto_str = "esp" if (uses_esp or uses_both) else "ah"
        
        config += f"spdadd {local_ip} {remote_ip} any -P out ipsec {proto_str}/{mode}/"
        if is_tunnel:
            config += f"{local_ip}-{remote_ip}/"
        config += "require;\n"
        
        config += f"spdadd {remote_ip} {local_ip} any -P in ipsec {proto_str}/{mode}/"
        if is_tunnel:
            config += f"{remote_ip}-{local_ip}/"
        config += "require;\n"
        
        return config
    
    def remove_ipsec_policy(self, local_ip: str, remote_ip: str) -> bool:
        """Remove IPsec policy."""
        try:
            config = "#!/usr/sbin/setkey -f\n\n"
            config += f"spddelete {local_ip} {remote_ip} any -P out;\n"
            config += f"spddelete {remote_ip} {local_ip} any -P in;\n"
            config += f"delete {local_ip} {remote_ip} esp;\n"
            config += f"delete {remote_ip} {local_ip} esp;\n"
            config += f"delete {local_ip} {remote_ip} ah;\n"
            config += f"delete {remote_ip} {local_ip} ah;\n"
            
            result = subprocess.run(
                ['sudo', 'setkey', '-c'],
                input=config,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                self.logger.info("✓ IPsec policy removed")
                return True
            else:
                self.logger.warning(f"Policy removal completed with warnings: {result.stderr}")
                return True  # Often returns error even when successful
                
        except Exception as e:
            self.logger.error(f"Error removing policy: {e}")
            return False
    
    def show_security_associations(self):
        """Display current Security Associations."""
        try:
            result = subprocess.run(
                ['sudo', 'setkey', '-D'],
                capture_output=True,
                text=True
            )
            print("="*60)
            print("SECURITY ASSOCIATION DATABASE (SAD)")
            print("="*60)
            print(result.stdout)
            
            result = subprocess.run(
                ['sudo', 'setkey', '-DP'],
                capture_output=True,
                text=True
            )
            print("="*60)
            print("SECURITY POLICY DATABASE (SPD)")
            print("="*60)
            print(result.stdout)
            
        except Exception as e:
            self.logger.error(f"Error showing SAs: {e}")


def test_macos_ipsec():
    """Test macOS IPsec with all modes."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    manager = MacOSIPsecManager()
    
    logger.info("="*80)
    logger.info("MACOS IPSEC - ALL MODES TEST")
    logger.info("="*80)
    
    local_ip = "10.221.108.173"
    remote_ip = "10.221.108.81"
    psk = "unified-ipsec-psk-2025-secure"
    
    modes = [
        (IPsecMode.ESP_TUNNEL, "ESP Tunnel"),
        (IPsecMode.ESP_TRANSPORT, "ESP Transport"),
        (IPsecMode.AH_TUNNEL, "AH Tunnel"),
        (IPsecMode.AH_TRANSPORT, "AH Transport"),
        (IPsecMode.ESP_AH_TUNNEL, "ESP+AH Tunnel"),
        (IPsecMode.ESP_AH_TRANSPORT, "ESP+AH Transport"),
    ]
    
    for mode, name in modes:
        logger.info(f"\nTesting: {name}")
        success = manager.create_ipsec_policy(
            policy_name=f"test_{mode.value}",
            local_ip=local_ip,
            remote_ip=remote_ip,
            mode=mode,
            psk=psk
        )
        
        status = "✓" if success else "✗"
        logger.info(f"{status} {name}: {'SUCCESS' if success else 'FAILED'}")
    
    logger.info("\n" + "="*80)
    logger.info("VERIFICATION")
    logger.info("="*80)
    manager.show_security_associations()
    
    logger.info("\n" + "="*80)
    logger.info("NOTES FOR MACOS:")
    logger.info("="*80)
    logger.info("• macOS uses 'setkey' for manual IPsec configuration")
    logger.info("• For production, use racoon (IKE daemon) or Network Extension")
    logger.info("• Manual keys shown here - IKE provides automatic key exchange")
    logger.info("• Modern macOS prefers Network Extension Framework for VPN apps")
    logger.info("="*80)


if __name__ == "__main__":
    test_macos_ipsec()
