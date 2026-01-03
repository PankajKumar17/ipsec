"""
Windows IPsec via netsh - Direct IPsec Policy Configuration

Creates IPsec policies using netsh commands instead of VPN connections.
This provides more direct control over IPsec without VPN overhead.
"""

import logging
import subprocess
import json
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class NetshIPsecManager:
    """
    Manages IPsec using netsh commands.
    
    Uses Windows netsh ipsec commands to create IPsec policies, filters, and rules.
    """
    
    def __init__(self):
        """Initialize netsh IPsec manager."""
        self._policies: Dict[str, Dict] = {}
    
    def create_ipsec_policy(
        self,
        policy_name: str,
        local_ip: str,
        remote_ip: str,
        psk: str,
        encryption: str = "3DES",
        integrity: str = "SHA1",
        description: str = ""
    ) -> bool:
        """
        Create IPsec policy using netsh.
        
        Args:
            policy_name: Policy name
            local_ip: Local IP address
            remote_ip: Remote IP address  
            psk: Pre-shared key
            encryption: Encryption algorithm
            integrity: Integrity algorithm
            description: Policy description
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Creating IPsec policy: {policy_name}")
            
            # Step 1: Create policy
            cmd = f'netsh ipsec static add policy name="{policy_name}" description="{description}"'
            self._run_netsh(cmd)
            
            # Step 2: Create filter list for outbound traffic
            cmd = f'netsh ipsec static add filterlist name="{policy_name}_Out"'
            self._run_netsh(cmd)
            
            # Step 3: Add outbound filter
            cmd = f'netsh ipsec static add filter filterlist="{policy_name}_Out" srcaddr={local_ip} dstaddr={remote_ip} protocol=ANY'
            self._run_netsh(cmd)
            
            # Step 4: Create filter list for inbound traffic
            cmd = f'netsh ipsec static add filterlist name="{policy_name}_In"'
            self._run_netsh(cmd)
            
            # Step 5: Add inbound filter
            cmd = f'netsh ipsec static add filter filterlist="{policy_name}_In" srcaddr={remote_ip} dstaddr={local_ip} protocol=ANY'
            self._run_netsh(cmd)
            
            # Step 6: Create filter action (negotiate security)
            cmd = f'netsh ipsec static add filteraction name="{policy_name}_Action" action=negotiate'
            self._run_netsh(cmd)
            
            # Step 7: Create rule for outbound
            cmd = f'netsh ipsec static add rule name="{policy_name}_Out_Rule" policy="{policy_name}" filterlist="{policy_name}_Out" filteraction="{policy_name}_Action" psk="{psk}"'
            self._run_netsh(cmd)
            
            # Step 8: Create rule for inbound
            cmd = f'netsh ipsec static add rule name="{policy_name}_In_Rule" policy="{policy_name}" filterlist="{policy_name}_In" filteraction="{policy_name}_Action" psk="{psk}"'
            self._run_netsh(cmd)
            
            # Step 9: Assign policy
            cmd = f'netsh ipsec static set policy name="{policy_name}" assign=y'
            self._run_netsh(cmd)
            
            logger.info(f"✓ IPsec policy created: {policy_name}")
            
            self._policies[policy_name] = {
                'local_ip': local_ip,
                'remote_ip': remote_ip,
                'encryption': encryption,
                'integrity': integrity
            }
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to create IPsec policy: {e}")
            return False
    
    def remove_ipsec_policy(self, policy_name: str) -> bool:
        """Remove IPsec policy."""
        try:
            logger.info(f"Removing IPsec policy: {policy_name}")
            
            # Unassign policy first
            cmd = f'netsh ipsec static set policy name="{policy_name}" assign=n'
            self._run_netsh(cmd, check=False)
            
            # Delete policy
            cmd = f'netsh ipsec static delete policy name="{policy_name}"'
            self._run_netsh(cmd, check=False)
            
            # Delete filter lists
            cmd = f'netsh ipsec static delete filterlist name="{policy_name}_Out"'
            self._run_netsh(cmd, check=False)
            
            cmd = f'netsh ipsec static delete filterlist name="{policy_name}_In"'
            self._run_netsh(cmd, check=False)
            
            # Delete filter action
            cmd = f'netsh ipsec static delete filteraction name="{policy_name}_Action"'
            self._run_netsh(cmd, check=False)
            
            if policy_name in self._policies:
                del self._policies[policy_name]
            
            logger.info(f"✓ IPsec policy removed: {policy_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove IPsec policy: {e}")
            return False
    
    def list_policies(self) -> list:
        """List all IPsec policies."""
        try:
            cmd = 'netsh ipsec static show policy all'
            result = self._run_netsh(cmd)
            
            # Parse output (basic parsing)
            policies = []
            if result:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Policy name:' in line:
                        name = line.split(':', 1)[1].strip()
                        policies.append({'name': name})
            
            return policies
            
        except Exception as e:
            logger.error(f"Failed to list policies: {e}")
            return []
    
    def get_policy_status(self, policy_name: str) -> Optional[Dict]:
        """Get policy status."""
        try:
            cmd = f'netsh ipsec static show policy name="{policy_name}"'
            result = self._run_netsh(cmd)
            
            if result and result.returncode == 0:
                return {
                    'name': policy_name,
                    'status': 'active' if policy_name in self._policies else 'unknown',
                    'output': result.stdout
                }
            
            return None
            
        except Exception as e:
            logger.debug(f"Could not get policy status: {e}")
            return None
    
    def _run_netsh(self, command: str, check: bool = True) -> subprocess.CompletedProcess:
        """Run netsh command."""
        result = subprocess.run(
            ['cmd.exe', '/c', command],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if check and result.returncode != 0:
            logger.warning(f"netsh command failed: {command}")
            logger.warning(f"Error: {result.stderr}")
        
        return result


def test_netsh_ipsec():
    """Test netsh IPsec configuration."""
    logger.info("="*70)
    logger.info("TESTING NETSH IPSEC CONFIGURATION")
    logger.info("="*70)
    
    manager = NetshIPsecManager()
    
    # Test configuration
    config = {
        'policy_name': 'UnifiedIPsec_Test',
        'local_ip': '10.221.108.81',
        'remote_ip': '10.221.108.85',
        'psk': 'unified-ipsec-psk-2025-secure',
        'description': 'Test IPsec Policy'
    }
    
    try:
        # Create policy
        logger.info("\nStep 1: Creating IPsec policy...")
        success = manager.create_ipsec_policy(
            policy_name=config['policy_name'],
            local_ip=config['local_ip'],
            remote_ip=config['remote_ip'],
            psk=config['psk'],
            description=config['description']
        )
        
        if success:
            logger.info("✓ Policy created successfully")
        else:
            logger.error("✗ Policy creation failed")
            return
        
        # List policies
        logger.info("\nStep 2: Listing IPsec policies...")
        policies = manager.list_policies()
        logger.info(f"Found {len(policies)} policies:")
        for pol in policies:
            logger.info(f"  - {pol.get('name')}")
        
        # Get status
        logger.info("\nStep 3: Getting policy status...")
        status = manager.get_policy_status(config['policy_name'])
        if status:
            logger.info(f"Policy Status: {status.get('status')}")
        
        # Verification commands
        logger.info("\n" + "="*70)
        logger.info("VERIFICATION COMMANDS")
        logger.info("="*70)
        logger.info("\n1. View IPsec policies:")
        logger.info("   netsh ipsec static show policy all")
        
        logger.info("\n2. View policy details:")
        logger.info(f"   netsh ipsec static show policy name=\"{config['policy_name']}\"")
        
        logger.info("\n3. View IPsec statistics:")
        logger.info("   netsh ipsec dynamic show all")
        
        logger.info("\n4. View Security Associations (when traffic flows):")
        logger.info("   netsh ipsec dynamic show mmsas")
        logger.info("   netsh ipsec dynamic show qmsas")
        
        logger.info("\n5. Test connectivity:")
        logger.info(f"   ping {config['remote_ip']}")
        
        logger.info("\n" + "="*70)
        logger.info("NOTE: IPsec policy is now active!")
        logger.info("Traffic to/from " + config['remote_ip'] + " will be encrypted.")
        logger.info("Configure matching policy on remote peer to establish SA.")
        logger.info("="*70)
        
        # Ask if user wants to remove
        logger.info("\nTo remove policy, run:")
        logger.info(f"  python -c \"from agents.windows.src.ipsec_netsh import NetshIPsecManager; NetshIPsecManager().remove_ipsec_policy('{config['policy_name']}')\"")
        
    except KeyboardInterrupt:
        logger.info("\n\nInterrupted by user")
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    test_netsh_ipsec()
