"""
Test Windows IKEv2 IPsec Tunnel Creation

Creates a real IPsec tunnel between two Windows machines using IKEv2.
"""

import os
import sys
import logging
import time

# Add agents/windows/src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'agents', 'windows', 'src'))

from ipsec_ikev2_manager import IKEv2Manager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_ipsec_tunnel():
    """Test IPsec tunnel creation and connectivity."""
    
    logger.info("=" * 70)
    logger.info("WINDOWS IKEv2 IPSEC TUNNEL TEST")
    logger.info("=" * 70)
    
    # Initialize IKEv2 manager
    ikev2_mgr = IKEv2Manager()
    
    # Test configuration
    test_configs = [
        {
            'name': 'IPsec_to_CYANIDE902',
            'remote_gateway': '10.221.108.1',
            'psk': 'unified-ipsec-psk-2025-secure',
            'encryption': 'AES256',
            'integrity': 'SHA384',
            'dh_group': 'DH14',
            'auto_connect': False
        },
        {
            'name': 'IPsec_to_MacOS',
            'remote_gateway': '10.221.108.173',
            'psk': 'unified-ipsec-psk-2025-secure',
            'encryption': 'AES256',
            'integrity': 'SHA384',
            'dh_group': 'DH14',
            'auto_connect': False
        },
        {
            'name': 'IPsec_to_Linux',
            'remote_gateway': '10.221.108.85',
            'psk': 'unified-ipsec-psk-2025-secure',
            'encryption': 'AES256',
            'integrity': 'SHA384',
            'dh_group': 'DH14',
            'auto_connect': False
        }
    ]
    
    try:
        # Step 1: Create tunnels
        logger.info("\n" + "=" * 70)
        logger.info("STEP 1: Creating IKEv2 Tunnels")
        logger.info("=" * 70)
        
        for config in test_configs:
            logger.info(f"\nCreating tunnel: {config['name']}")
            logger.info(f"  Remote Gateway: {config['remote_gateway']}")
            logger.info(f"  Encryption: {config['encryption']}")
            logger.info(f"  Integrity: {config['integrity']}")
            logger.info(f"  DH Group: {config['dh_group']}")
            
            success = ikev2_mgr.create_ipsec_tunnel(
                connection_name=config['name'],
                remote_gateway=config['remote_gateway'],
                psk=config['psk'],
                encryption=config['encryption'],
                integrity=config['integrity'],
                dh_group=config['dh_group'],
                auto_connect=config['auto_connect']
            )
            
            if success:
                logger.info(f"✓ Tunnel created successfully: {config['name']}")
            else:
                logger.error(f"✗ Failed to create tunnel: {config['name']}")
        
        # Step 2: List all connections
        logger.info("\n" + "=" * 70)
        logger.info("STEP 2: Listing VPN Connections")
        logger.info("=" * 70)
        
        connections = ikev2_mgr.list_connections()
        logger.info(f"\nFound {len(connections)} VPN connections:")
        
        for conn in connections:
            logger.info(f"\n  Name: {conn.get('Name')}")
            logger.info(f"  Server: {conn.get('ServerAddress')}")
            logger.info(f"  Tunnel Type: {conn.get('TunnelType')}")
            logger.info(f"  Status: {conn.get('ConnectionStatus')}")
            logger.info(f"  Encryption: {conn.get('EncryptionLevel')}")
        
        # Step 3: Test connection to first tunnel
        logger.info("\n" + "=" * 70)
        logger.info("STEP 3: Testing Connection")
        logger.info("=" * 70)
        
        test_tunnel = test_configs[0]['name']
        logger.info(f"\nAttempting to connect to: {test_tunnel}")
        logger.info("NOTE: This will fail if remote peer is not configured!")
        logger.info("      Configure strongSwan on Linux peer first.")
        
        success = ikev2_mgr.connect(test_tunnel)
        
        if success:
            logger.info(f"✓ Connected to {test_tunnel}")
            
            # Wait a bit
            time.sleep(2)
            
            # Get status
            status = ikev2_mgr.get_connection_status(test_tunnel)
            if status:
                logger.info("\nConnection Status:")
                logger.info(f"  Name: {status.get('name')}")
                logger.info(f"  Server: {status.get('server')}")
                logger.info(f"  Status: {status.get('connection_status')}")
                logger.info(f"  Tunnel Type: {status.get('tunnel_type')}")
            
            # Test connectivity
            remote_ip = test_configs[0]['remote_gateway']
            logger.info(f"\nTesting ping to {remote_ip}...")
            
            if ikev2_mgr.test_connectivity(test_tunnel, remote_ip):
                logger.info(f"✓ Ping successful to {remote_ip}")
            else:
                logger.warning(f"✗ Ping failed to {remote_ip}")
            
            # Disconnect
            logger.info(f"\nDisconnecting from {test_tunnel}...")
            ikev2_mgr.disconnect(test_tunnel)
            
        else:
            logger.warning(f"✗ Failed to connect to {test_tunnel}")
            logger.warning("This is expected if remote peer is not configured")
        
        # Step 4: Verify with PowerShell commands
        logger.info("\n" + "=" * 70)
        logger.info("STEP 4: Verification Commands")
        logger.info("=" * 70)
        
        logger.info("\nRun these commands to verify IPsec configuration:")
        logger.info("\n1. List VPN connections:")
        logger.info("   Get-VpnConnection")
        
        logger.info("\n2. View IPsec configuration:")
        for config in test_configs:
            logger.info(f"   Get-VpnConnection -Name '{config['name']}' | fl")
        
        logger.info("\n3. View IPsec Security Associations (when connected):")
        logger.info("   Get-NetIPsecMainModeSA")
        logger.info("   Get-NetIPsecQuickModeSA")
        
        logger.info("\n4. Test connection manually:")
        logger.info(f"   rasdial {test_tunnel}")
        
        logger.info("\n5. View IPsec statistics:")
        logger.info("   netsh ipsec dynamic show all")
        
        logger.info("\n6. Capture encrypted traffic with Wireshark:")
        logger.info("   - Look for ESP (Protocol 50) packets")
        logger.info("   - Verify encrypted payload")
        
        logger.info("\n" + "=" * 70)
        logger.info("TEST COMPLETE")
        logger.info("=" * 70)
        
        logger.info("\nNext Steps:")
        logger.info("  1. Configure strongSwan on Linux peer (10.221.108.85)")
        logger.info("  2. Configure MacOS IPsec")
        logger.info("  3. Test connectivity between all peers")
        logger.info("  4. Capture Wireshark traces showing ESP encryption")
        logger.info("  5. Document latency measurements")
        
        return True
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def cleanup_test_tunnels():
    """Remove test tunnels."""
    logger.info("\nCleaning up test tunnels...")
    
    ikev2_mgr = IKEv2Manager()
    
    test_names = [
        'IPsec_to_CYANIDE902',
        'IPsec_to_MacOS',
        'IPsec_to_Linux'
    ]
    
    for name in test_names:
        try:
            ikev2_mgr.remove_tunnel(name)
            logger.info(f"✓ Removed: {name}")
        except Exception as e:
            logger.debug(f"Could not remove {name}: {e}")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Windows IKEv2 IPsec tunnels')
    parser.add_argument('--cleanup', action='store_true',
                        help='Remove test tunnels')
    
    args = parser.parse_args()
    
    if args.cleanup:
        cleanup_test_tunnels()
    else:
        try:
            test_ipsec_tunnel()
        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
            sys.exit(1)
        except Exception as e:
            logger.error(f"Test failed: {e}")
            sys.exit(1)
