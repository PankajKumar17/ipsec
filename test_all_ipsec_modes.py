"""
Test All IPsec Modes - Windows WFP Implementation

This script tests all IPsec modes:
1. ESP Tunnel Mode
2. ESP Transport Mode
3. AH Tunnel Mode
4. AH Transport Mode
5. ESP+AH Tunnel Mode
6. ESP+AH Transport Mode
"""

import sys
import logging
import time
from pathlib import Path

# Add paths for imports
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'agents'))
sys.path.insert(0, str(project_root / 'agents' / 'windows' / 'src'))

# Import directly from the module
from ipsec_wfp import WFPIPsecManager, IPsecMode, CryptoSuite

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_mode(
    manager: WFPIPsecManager,
    mode: IPsecMode,
    local_ip: str,
    remote_ip: str,
    psk: str,
    crypto_suite: CryptoSuite = CryptoSuite.ESP_AES256_SHA256
):
    """Test a specific IPsec mode."""
    rule_name = f"UnifiedIPsec_Test_{mode.value.replace('-', '_')}"
    
    logger.info("\n" + "="*80)
    logger.info(f"TESTING: {mode.value.upper()}")
    logger.info("="*80)
    logger.info(f"Rule Name: {rule_name}")
    logger.info(f"Local IP: {local_ip}")
    logger.info(f"Remote IP: {remote_ip}")
    logger.info(f"Crypto Suite: {crypto_suite.value}")
    logger.info("-"*80)
    
    # Clean up any existing rule
    manager.remove_connection_security_rule(rule_name)
    time.sleep(1)
    
    # Create rule
    success = manager.create_ipsec_connection_security_rule(
        rule_name=rule_name,
        local_ip=local_ip,
        remote_ip=remote_ip,
        psk=psk,
        mode=mode,
        crypto_suite=crypto_suite
    )
    
    if success:
        logger.info(f"✓ {mode.value} rule created successfully")
        logger.info(f"\nVerification command:")
        logger.info(f'  netsh advfirewall consec show rule name="{rule_name}"')
        return True
    else:
        logger.error(f"✗ Failed to create {mode.value} rule")
        return False


def main():
    """Main test function."""
    logger.info("="*80)
    logger.info("UNIFIED IPSEC SOLUTION - ALL MODES TEST")
    logger.info("="*80)
    
    # Configuration
    local_ip = "10.221.108.81"
    remote_ip = "10.221.108.85"
    psk = "unified-ipsec-psk-2025-secure"
    
    manager = WFPIPsecManager()
    
    # Test all modes
    modes_to_test = [
        (IPsecMode.ESP_TUNNEL, CryptoSuite.ESP_AES256_SHA256),
        (IPsecMode.ESP_TRANSPORT, CryptoSuite.ESP_AES256_SHA256),
        (IPsecMode.AH_TUNNEL, CryptoSuite.AH_SHA256),
        (IPsecMode.AH_TRANSPORT, CryptoSuite.AH_SHA256),
        (IPsecMode.ESP_AH_TUNNEL, CryptoSuite.ESP_AES256_SHA256),
        (IPsecMode.ESP_AH_TRANSPORT, CryptoSuite.ESP_AES256_SHA256),
    ]
    
    results = {}
    
    for mode, crypto in modes_to_test:
        success = test_mode(manager, mode, local_ip, remote_ip, psk, crypto)
        results[mode.value] = success
        time.sleep(2)  # Brief pause between tests
    
    # Summary
    logger.info("\n" + "="*80)
    logger.info("TEST SUMMARY")
    logger.info("="*80)
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    for mode, success in results.items():
        status = "✓ PASS" if success else "✗ FAIL"
        logger.info(f"{status} - {mode}")
    
    logger.info("-"*80)
    logger.info(f"Total: {total} | Passed: {passed} | Failed: {total - passed}")
    logger.info("="*80)
    
    # View all rules
    logger.info("\n" + "="*80)
    logger.info("VERIFICATION COMMANDS")
    logger.info("="*80)
    logger.info("\n1. List all connection security rules:")
    logger.info("   netsh advfirewall consec show rule name=all")
    logger.info("\n2. View Main Mode SAs (IKE Phase 1):")
    logger.info("   netsh advfirewall monitor show mmsa all")
    logger.info("\n3. View Quick Mode SAs (ESP/AH Phase 2):")
    logger.info("   netsh advfirewall monitor show qmsa all")
    logger.info("\n4. Test connectivity (will trigger negotiation):")
    logger.info(f"   ping {remote_ip}")
    logger.info("\n5. View with PowerShell:")
    logger.info("   Get-NetIPsecMainModeSA")
    logger.info("   Get-NetIPsecQuickModeSA")
    logger.info("="*80)
    
    # Additional crypto suites test
    logger.info("\n" + "="*80)
    logger.info("TESTING ADDITIONAL CRYPTO SUITES")
    logger.info("="*80)
    
    crypto_tests = [
        ("ESP Tunnel AES-128-SHA256", IPsecMode.ESP_TUNNEL, CryptoSuite.ESP_AES128_SHA256),
        ("ESP Tunnel AES-192-SHA256", IPsecMode.ESP_TUNNEL, CryptoSuite.ESP_AES192_SHA256),
        ("ESP Tunnel AES-256-GCM", IPsecMode.ESP_TUNNEL, CryptoSuite.ESP_AES256_GCM),
        ("ESP Tunnel AES-128-GCM", IPsecMode.ESP_TUNNEL, CryptoSuite.ESP_AES128_GCM),
        ("AH Tunnel SHA-256", IPsecMode.AH_TUNNEL, CryptoSuite.AH_SHA256),
        ("ESP+AH Combined SHA-256", IPsecMode.ESP_AH_TUNNEL, CryptoSuite.ESP_AES256_SHA256),
    ]
    
    for test_name, mode, crypto in crypto_tests:
        rule_name = f"UnifiedIPsec_Crypto_{test_name.replace(' ', '_').replace('-', '_').replace('+', '_')}"
        logger.info(f"\nTesting: {test_name}")
        manager.remove_connection_security_rule(rule_name)
        time.sleep(1)
        
        success = manager.create_ipsec_connection_security_rule(
            rule_name=rule_name,
            local_ip=local_ip,
            remote_ip=remote_ip,
            psk=psk,
            mode=mode,
            crypto_suite=crypto
        )
        
        status = "✓" if success else "✗"
        logger.info(f"{status} {test_name}: {'SUCCESS' if success else 'FAILED'}")
    
    logger.info("\n" + "="*80)
    logger.info("ALL TESTS COMPLETED")
    logger.info("="*80)
    logger.info("\nNOTE: Rules are created but SAs will only be established when:")
    logger.info("  1. Remote peer has matching IPsec configuration")
    logger.info("  2. Network traffic flows between endpoints")
    logger.info("  3. Both sides initiate IKE negotiation")
    logger.info("\nTo clean up test rules, run:")
    logger.info('  netsh advfirewall consec delete rule name=all')
    logger.info("  (WARNING: This removes ALL connection security rules!)")
    logger.info("="*80)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\n\nTest interrupted by user")
    except Exception as e:
        logger.error(f"\n\nTest failed with error: {e}", exc_info=True)
