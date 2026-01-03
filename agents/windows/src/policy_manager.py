"""
Windows Policy Manager

Manages IPsec policies on Windows systems.
"""

import os
import json
import logging
import subprocess
from typing import Dict, List, Any, Optional
from datetime import datetime

from common.models import (
    TunnelConfig,
    TunnelStatus,
    ConnectionType,
    AuthMethod
)
from wfp_manager import WFPManager, IPsecCipherConfig, IPsecSALifetime

logger = logging.getLogger(__name__)


class WindowsPolicyManager:
    """
    Windows IPsec policy manager.
    
    Manages IPsec policies using both WFP APIs and netsh commands.
    """
    
    def __init__(self, wfp_manager: WFPManager = None):
        """
        Initialize policy manager.
        
        Args:
            wfp_manager: WFP manager instance
        """
        self.wfp = wfp_manager or WFPManager()
        self._policies: Dict[str, Dict] = {}
        self._policy_file = os.path.join(
            os.environ.get('PROGRAMDATA', 'C:\\ProgramData'),
            'UnifiedIPsec',
            'policies.json'
        )
    
    def initialize(self) -> bool:
        """Initialize policy manager."""
        # Ensure directory exists
        os.makedirs(os.path.dirname(self._policy_file), exist_ok=True)
        
        # Load existing policies
        self._load_policies()
        
        # Initialize WFP
        return self.wfp.initialize()
    
    def _load_policies(self):
        """Load policies from disk."""
        try:
            if os.path.exists(self._policy_file):
                with open(self._policy_file, 'r') as f:
                    self._policies = json.load(f)
                logger.info(f"Loaded {len(self._policies)} policies")
        except Exception as e:
            logger.error(f"Failed to load policies: {e}")
    
    def _save_policies(self):
        """Save policies to disk."""
        try:
            with open(self._policy_file, 'w') as f:
                json.dump(self._policies, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save policies: {e}")
    
    def apply_tunnel_config(self, tunnel: TunnelConfig) -> bool:
        """
        Apply tunnel configuration as IPsec policy.
        
        Args:
            tunnel: Tunnel configuration
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Applying tunnel config: {tunnel.name}")
            
            # Create cipher config from tunnel
            cipher_config = IPsecCipherConfig(
                encryption=tunnel.ike_proposal.encryption.value,
                integrity=tunnel.ike_proposal.integrity.value,
                dh_group=tunnel.ike_proposal.dh_group.value
            )
            
            # Create lifetime config
            lifetime = IPsecSALifetime(
                lifetime_seconds=tunnel.esp_proposal.lifetime
            )
            
            # Apply via WFP for each traffic selector
            for ts in tunnel.traffic_selectors:
                for local_subnet in ts.local_subnets:
                    for remote_subnet in ts.remote_subnets:
                        policy_id = f"{tunnel.id}_{local_subnet}_{remote_subnet}"
                        
                        success = self.wfp.add_ipsec_policy(
                            policy_id=policy_id,
                            name=tunnel.name,
                            local_address=str(local_subnet),
                            remote_address=str(remote_subnet),
                            cipher_config=cipher_config,
                            lifetime=lifetime,
                            auth_method=tunnel.peer.auth_method.value
                        )
                        
                        if not success:
                            logger.error(f"Failed to add policy for {local_subnet} -> {remote_subnet}")
                            return False
            
            # Store policy
            self._policies[tunnel.id] = {
                'tunnel': tunnel.to_dict(),
                'applied_at': datetime.utcnow().isoformat(),
                'status': 'active'
            }
            self._save_policies()
            
            logger.info(f"Successfully applied tunnel config: {tunnel.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to apply tunnel config: {e}")
            return False
    
    def remove_tunnel_config(self, tunnel_id: str) -> bool:
        """
        Remove tunnel configuration.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            True if successful
        """
        try:
            if tunnel_id not in self._policies:
                logger.warning(f"Tunnel not found: {tunnel_id}")
                return True
            
            # Remove associated WFP policies
            policy_data = self._policies[tunnel_id]
            tunnel = TunnelConfig.from_dict(policy_data['tunnel'])
            
            for ts in tunnel.traffic_selectors:
                for local_subnet in ts.local_subnets:
                    for remote_subnet in ts.remote_subnets:
                        policy_id = f"{tunnel.id}_{local_subnet}_{remote_subnet}"
                        self.wfp.remove_ipsec_policy(policy_id)
            
            del self._policies[tunnel_id]
            self._save_policies()
            
            logger.info(f"Removed tunnel config: {tunnel_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove tunnel config: {e}")
            return False
    
    def get_policy_status(self, tunnel_id: str) -> Optional[Dict]:
        """
        Get policy status.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            Policy status dictionary
        """
        if tunnel_id not in self._policies:
            return None
        
        policy = self._policies[tunnel_id]
        
        # Get SA stats
        wfp_policies = self.wfp.list_policies()
        tunnel_policies = [p for p in wfp_policies if p.get('id', '').startswith(tunnel_id)]
        
        return {
            'tunnel_id': tunnel_id,
            'status': policy.get('status', 'unknown'),
            'applied_at': policy.get('applied_at'),
            'wfp_policies': len(tunnel_policies),
            'tunnel_config': policy.get('tunnel')
        }
    
    def list_policies(self) -> List[Dict]:
        """List all managed policies."""
        return [
            {
                'id': tunnel_id,
                'name': data.get('tunnel', {}).get('name', 'Unknown'),
                'status': data.get('status', 'unknown'),
                'applied_at': data.get('applied_at')
            }
            for tunnel_id, data in self._policies.items()
        ]
    
    def apply_from_netsh(self, policy_name: str, policy_config: str) -> bool:
        """
        Apply policy using netsh (for legacy support).
        
        Args:
            policy_name: Policy name
            policy_config: Netsh-compatible policy configuration
        
        Returns:
            True if successful
        """
        try:
            # Write config to temp file
            temp_file = os.path.join(os.environ.get('TEMP', 'C:\\Temp'), f'{policy_name}.txt')
            with open(temp_file, 'w') as f:
                f.write(policy_config)
            
            # Apply via netsh
            result = subprocess.run(
                ['netsh', '-f', temp_file],
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.error(f"netsh failed: {result.stderr}")
                return False
            
            logger.info(f"Applied policy via netsh: {policy_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to apply netsh policy: {e}")
            return False
        finally:
            # Cleanup temp file
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def export_policy(self, tunnel_id: str, format: str = 'json') -> Optional[str]:
        """
        Export policy configuration.
        
        Args:
            tunnel_id: Tunnel ID
            format: Export format ('json', 'netsh')
        
        Returns:
            Exported configuration string
        """
        if tunnel_id not in self._policies:
            return None
        
        policy = self._policies[tunnel_id]
        
        if format == 'json':
            return json.dumps(policy, indent=2, default=str)
        
        elif format == 'netsh':
            return self._generate_netsh_config(policy['tunnel'])
        
        return None
    
    def _generate_netsh_config(self, tunnel: Dict) -> str:
        """Generate netsh-compatible configuration."""
        lines = [
            '# IPsec Policy Configuration',
            f'# Generated for tunnel: {tunnel.get("name", "Unknown")}',
            '',
            'pushd ipsec static',
            '',
            f'add policy name="{tunnel.get("name", "Policy")}"',
        ]
        
        # Add filter list
        for i, ts in enumerate(tunnel.get('traffic_selectors', [])):
            for local in ts.get('local_subnets', []):
                for remote in ts.get('remote_subnets', []):
                    lines.append(
                        f'add filterlist name="FilterList{i}" '
                        f'srcaddr={local} dstaddr={remote}'
                    )
        
        # Add filter action
        ike = tunnel.get('ike_proposal', {})
        esp = tunnel.get('esp_proposal', {})
        
        lines.append(
            f'add filteraction name="IPsecAction" '
            f'action=negotiate '
            f'qmpfs=dhgroup{ike.get("dh_group", 14)}'
        )
        
        lines.append('popd')
        
        return '\n'.join(lines)
    
    def sync_policies(self, tunnels: List[TunnelConfig]) -> Dict[str, bool]:
        """
        Synchronize policies with desired state.
        
        Args:
            tunnels: List of desired tunnel configurations
        
        Returns:
            Dictionary of tunnel_id -> success status
        """
        results = {}
        desired_ids = {t.id for t in tunnels}
        current_ids = set(self._policies.keys())
        
        # Remove policies that shouldn't exist
        for tunnel_id in current_ids - desired_ids:
            results[tunnel_id] = self.remove_tunnel_config(tunnel_id)
        
        # Add or update policies
        for tunnel in tunnels:
            if tunnel.enabled:
                results[tunnel.id] = self.apply_tunnel_config(tunnel)
            elif tunnel.id in self._policies:
                results[tunnel.id] = self.remove_tunnel_config(tunnel.id)
        
        return results
    
    def shutdown(self):
        """Shutdown policy manager."""
        self._save_policies()
        self.wfp.shutdown()
