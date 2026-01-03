"""
Windows IPsec using Windows Filtering Platform (WFP)
Modern approach using Windows Firewall with Advanced Security

Supports all IPsec modes:
- ESP Tunnel Mode
- ESP Transport Mode
- AH Tunnel Mode
- AH Transport Mode
- ESP+AH Combined Tunnel Mode
- ESP+AH Combined Transport Mode
"""

import subprocess
import logging
from typing import Dict, Optional, List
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


class CryptoSuite(Enum):
    """Cryptographic suites for IPsec.
    
    Note: Windows netsh only supports sha1, sha256 for standard ESP/AH.
    SHA-384 and SHA-512 are NOT supported by Windows IPsec.
    """
    # ESP Encryption + Integrity (format: esp:integrity-encryption)
    ESP_AES256_SHA256 = 'esp:sha256-aes256'
    ESP_AES192_SHA256 = 'esp:sha256-aes192'
    ESP_AES128_SHA256 = 'esp:sha256-aes128'
    ESP_3DES_SHA256 = 'esp:sha256-3des'
    
    # ESP with SHA-1 (legacy, not recommended)
    ESP_AES256_SHA1 = 'esp:sha1-aes256'
    ESP_AES128_SHA1 = 'esp:sha1-aes128'
    
    # ESP with GCM (AEAD - combined encryption/integrity)
    # GCM requires same algorithm for both integrity and encryption
    ESP_AES256_GCM = 'esp:aesgcm256-aesgcm256'
    ESP_AES192_GCM = 'esp:aesgcm192-aesgcm192'
    ESP_AES128_GCM = 'esp:aesgcm128-aesgcm128'
    
    # ESP with AESGMAC (GMAC mode)
    ESP_AES256_GMAC = 'esp:aesgmac256-none'
    ESP_AES192_GMAC = 'esp:aesgmac192-none'
    ESP_AES128_GMAC = 'esp:aesgmac128-none'
    
    # AH Authentication only (format: ah:integrity)
    AH_SHA256 = 'ah:sha256'
    AH_SHA1 = 'ah:sha1'  # legacy, not recommended


class WFPIPsecManager:
    """Manages IPsec using Windows Filtering Platform"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def create_ipsec_connection_security_rule(
        self,
        rule_name: str,
        local_ip: str,
        remote_ip: str,
        psk: str = None,
        mode: IPsecMode = IPsecMode.ESP_TUNNEL,
        crypto_suite: CryptoSuite = CryptoSuite.ESP_AES256_SHA256,
        dh_group: str = 'dhgroup14',
        lifetime: str = '60min+100000kb',
        description: str = "IPsec tunnel created by Unified IPsec Solution"
    ) -> bool:
        """
        Create IPsec Connection Security Rule using netsh advfirewall
        
        Args:
            rule_name: Name for the connection security rule
            local_ip: Local endpoint IP
            remote_ip: Remote endpoint IP
            psk: Pre-shared key for authentication (optional if using certificates)
            mode: IPsec mode (ESP/AH, Tunnel/Transport)
            crypto_suite: Cryptographic algorithms to use
            dh_group: Diffie-Hellman group for PFS
            lifetime: SA lifetime (e.g., '60min+100000kb')
            description: Rule description
        
        Returns:
            True if successful, False otherwise
        """
        try:
            self.logger.info(f"Creating IPsec Connection Security Rule: {rule_name}")
            self.logger.info(f"  Mode: {mode.value}")
            self.logger.info(f"  Crypto: {crypto_suite.value}")
            
            # Determine mode parameters
            is_tunnel = 'tunnel' in mode.value
            netsh_mode = 'tunnel' if is_tunnel else 'transport'
            
            # Build QM security methods based on mode
            qm_methods = self._build_qm_security_methods(mode, crypto_suite, lifetime)
            
            # Base command
            cmd = [
                'netsh', 'advfirewall', 'consec', 'add', 'rule',
                f'name={rule_name}',
                f'endpoint1={local_ip}',
                f'endpoint2={remote_ip}',
                'action=requireinrequireout',
                'protocol=any',
                f'mode={netsh_mode}',
                'type=dynamic'
            ]
            
            # Add tunnel endpoints if tunnel mode
            if is_tunnel:
                cmd.extend([
                    f'localtunnelendpoint={local_ip}',
                    f'remotetunnelendpoint={remote_ip}'
                ])
            
            # Add PFS and QM methods
            cmd.extend([
                f'qmpfs={dh_group}',
                f'qmsecmethods={qm_methods}'
            ])
            
            # Add authentication
            if psk:
                cmd.extend([
                    'auth1=computerpsk',
                    f'auth1psk={psk}'
                ])
            else:
                cmd.extend([
                    'auth1=computercert',
                    'auth1ca="CN=UnifiedIPsec CA"'
                ])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0:
                self.logger.info(f"✓ Connection Security Rule created: {rule_name}")
                return True
            else:
                self.logger.error(f"Failed to create rule:")
                self.logger.error(f"Return code: {result.returncode}")
                self.logger.error(f"Stdout: {result.stdout}")
                self.logger.error(f"Stderr: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error creating connection security rule: {e}")
            return False
    
    def _build_qm_security_methods(
        self,
        mode: IPsecMode,
        crypto_suite: CryptoSuite,
        lifetime: str
    ) -> str:
        """
        Build Quick Mode security methods string based on mode.
        
        Args:
            mode: IPsec mode
            crypto_suite: Cryptographic suite
            lifetime: SA lifetime
            
        Returns:
            QM security methods string for netsh command
            
        Format:
            ESP only: esp:integrity-encryption+lifetime
            AH only: ah:integrity+lifetime
            ESP+AH: ah:integrity+esp:integrity-encryption+lifetime
        """
        if mode == IPsecMode.ESP_TUNNEL or mode == IPsecMode.ESP_TRANSPORT:
            # ESP only: esp:integrity-encryption+lifetime
            return f"{crypto_suite.value}+{lifetime}"
        
        elif mode == IPsecMode.AH_TUNNEL or mode == IPsecMode.AH_TRANSPORT:
            # AH only: ah:integrity+lifetime
            # If user provided ESP crypto, extract the integrity part for AH
            if 'esp:' in crypto_suite.value:
                # Extract integrity from esp:integrity-encryption
                integrity = crypto_suite.value.split(':')[1].split('-')[0]
                return f"ah:{integrity}+{lifetime}"
            else:
                # Already AH format
                return f"{crypto_suite.value}+{lifetime}"
        
        elif mode == IPsecMode.ESP_AH_TUNNEL or mode == IPsecMode.ESP_AH_TRANSPORT:
            # ESP + AH combined: ah:integrity+esp:integrity-encryption+lifetime
            # Extract integrity algorithm from ESP crypto suite
            if 'esp:' in crypto_suite.value:
                # Parse esp:integrity-encryption
                parts = crypto_suite.value.split(':')
                if len(parts) > 1:
                    integrity_enc = parts[1].split('-')
                    if len(integrity_enc) >= 2:
                        integrity = integrity_enc[0]
                        encryption = integrity_enc[1]
                        return f"ah:{integrity}+esp:{integrity}-{encryption}+{lifetime}"
            
            # Fallback: assume sha256-aes256
            return f"ah:sha256+esp:sha256-aes256+{lifetime}"
        
        # Default
        return f"{crypto_suite.value}+{lifetime}"
    
    def list_connection_security_rules(self) -> list:
        """List all connection security rules"""
        try:
            result = subprocess.run(
                ['netsh', 'advfirewall', 'consec', 'show', 'rule', 'name=all'],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0:
                return result.stdout.split('\n')
            return []
            
        except Exception as e:
            self.logger.error(f"Error listing rules: {e}")
            return []
    
    def remove_connection_security_rule(self, rule_name: str) -> bool:
        """Remove a connection security rule"""
        try:
            result = subprocess.run(
                ['netsh', 'advfirewall', 'consec', 'delete', 'rule', f'name={rule_name}'],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0:
                self.logger.info(f"✓ Connection Security Rule removed: {rule_name}")
                return True
            else:
                self.logger.error(f"Failed to remove rule: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error removing rule: {e}")
            return False
    
    def show_ipsec_stats(self):
        """Show IPsec statistics and security associations"""
        try:
            self.logger.info("\n" + "="*60)
            self.logger.info("IPSEC MAIN MODE STATISTICS")
            self.logger.info("="*60)
            
            result = subprocess.run(
                ['netsh', 'advfirewall', 'monitor', 'show', 'mmsa', 'all'],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            print(result.stdout)
            
            self.logger.info("\n" + "="*60)
            self.logger.info("IPSEC QUICK MODE STATISTICS")
            self.logger.info("="*60)
            
            result = subprocess.run(
                ['netsh', 'advfirewall', 'monitor', 'show', 'qmsa', 'all'],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            print(result.stdout)
            
        except Exception as e:
            self.logger.error(f"Error showing stats: {e}")


def test_wfp_ipsec():
    """Test WFP IPsec connection security rule creation"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    manager = WFPIPsecManager()
    
    logger.info("="*70)
    logger.info("TESTING WINDOWS FILTERING PLATFORM IPSEC")
    logger.info("="*70)
    
    # Test configuration
    rule_name = "UnifiedIPsec_WFP_Test"
    local_ip = "10.221.108.81"
    remote_ip = "10.221.108.85"
    psk = "unified-ipsec-psk-2025-secure"
    
    logger.info(f"\nStep 1: Creating Connection Security Rule...")
    logger.info(f"  Rule Name: {rule_name}")
    logger.info(f"  Local IP: {local_ip}")
    logger.info(f"  Remote IP: {remote_ip}")
    logger.info(f"  PSK: {psk}")
    
    success = manager.create_ipsec_connection_security_rule(
        rule_name=rule_name,
        local_ip=local_ip,
        remote_ip=remote_ip,
        psk=psk
    )
    
    if success:
        logger.info("\n✓ Connection Security Rule created successfully")
    else:
        logger.error("\n✗ Failed to create Connection Security Rule")
        return
    
    logger.info(f"\nStep 2: Listing Connection Security Rules...")
    rules = manager.list_connection_security_rules()
    logger.info(f"Found {len([r for r in rules if r.strip()])} rule entries")
    
    logger.info(f"\nStep 3: Checking IPsec Statistics...")
    manager.show_ipsec_stats()
    
    logger.info("\n" + "="*70)
    logger.info("VERIFICATION COMMANDS")
    logger.info("="*70)
    logger.info("\n1. View all connection security rules:")
    logger.info(f"   netsh advfirewall consec show rule name=all")
    logger.info("\n2. View specific rule:")
    logger.info(f"   netsh advfirewall consec show rule name=\"{rule_name}\"")
    logger.info("\n3. View Main Mode SAs:")
    logger.info(f"   netsh advfirewall monitor show mmsa all")
    logger.info("\n4. View Quick Mode SAs:")
    logger.info(f"   netsh advfirewall monitor show qmsa all")
    logger.info("\n5. Test connectivity:")
    logger.info(f"   ping {remote_ip}")
    logger.info("\n" + "="*70)
    logger.info("NOTE: Connection Security Rule is now active!")
    logger.info(f"Traffic to/from {remote_ip} will trigger IPsec negotiation.")
    logger.info("Configure matching policy on remote peer to establish SAs.")
    logger.info("="*70)
    logger.info(f"\nTo remove rule, run:")
    logger.info(f'  netsh advfirewall consec delete rule name="{rule_name}"')


if __name__ == "__main__":
    test_wfp_ipsec()
