"""
XFRM Interface Module

Manages Linux XFRM (IPsec) interfaces and routing.
"""

import os
import re
import logging
import subprocess
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class XFRMPolicy:
    """XFRM policy definition."""
    src: str
    dst: str
    proto: str = 'any'
    sport: Optional[int] = None
    dport: Optional[int] = None
    direction: str = 'out'  # in, out, fwd
    action: str = 'ipsec'
    priority: int = 0
    mark: Optional[int] = None


@dataclass
class XFRMState:
    """XFRM state (SA) definition."""
    src: str
    dst: str
    proto: str = 'esp'
    spi: str = ''
    mode: str = 'tunnel'
    encryption: str = 'aes'
    enc_key: str = ''
    auth: str = 'sha256'
    auth_key: str = ''
    reqid: int = 0


class XFRMInterface:
    """
    Linux XFRM interface manager.
    
    Manages IPsec policies, states, and virtual interfaces
    using the ip xfrm command-line tools.
    """
    
    def __init__(self):
        """Initialize XFRM interface manager."""
        self._policies: Dict[str, XFRMPolicy] = {}
        self._states: Dict[str, XFRMState] = {}
        self._interfaces: Dict[str, Dict] = {}
    
    def create_xfrm_interface(
        self,
        name: str,
        if_id: int,
        physical_dev: str = None
    ) -> bool:
        """
        Create XFRM interface.
        
        Args:
            name: Interface name
            if_id: Interface ID
            physical_dev: Physical device to bind to
        
        Returns:
            True if successful
        """
        try:
            cmd = ['ip', 'link', 'add', name, 'type', 'xfrm', 'if_id', str(if_id)]
            
            if physical_dev:
                cmd.extend(['dev', physical_dev])
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Bring interface up
            subprocess.run(
                ['ip', 'link', 'set', name, 'up'],
                check=True,
                capture_output=True
            )
            
            self._interfaces[name] = {
                'if_id': if_id,
                'physical_dev': physical_dev
            }
            
            logger.info(f"Created XFRM interface: {name} (if_id={if_id})")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to create XFRM interface: {e.stderr.decode()}")
            return False
    
    def delete_xfrm_interface(self, name: str) -> bool:
        """
        Delete XFRM interface.
        
        Args:
            name: Interface name
        
        Returns:
            True if successful
        """
        try:
            subprocess.run(
                ['ip', 'link', 'del', name],
                check=True,
                capture_output=True
            )
            
            if name in self._interfaces:
                del self._interfaces[name]
            
            logger.info(f"Deleted XFRM interface: {name}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to delete XFRM interface: {e.stderr.decode()}")
            return False
    
    def add_policy(self, policy: XFRMPolicy, policy_id: str = None) -> bool:
        """
        Add XFRM policy.
        
        Args:
            policy: Policy definition
            policy_id: Unique policy identifier
        
        Returns:
            True if successful
        """
        try:
            cmd = [
                'ip', 'xfrm', 'policy', 'add',
                'src', policy.src,
                'dst', policy.dst,
                'dir', policy.direction
            ]
            
            if policy.proto != 'any':
                cmd.extend(['proto', policy.proto])
            
            if policy.sport:
                cmd.extend(['sport', str(policy.sport)])
            
            if policy.dport:
                cmd.extend(['dport', str(policy.dport)])
            
            if policy.mark:
                cmd.extend(['mark', str(policy.mark)])
            
            cmd.extend(['priority', str(policy.priority)])
            
            # Action
            if policy.action == 'ipsec':
                cmd.extend(['tmpl', 'proto', 'esp', 'mode', 'tunnel'])
            elif policy.action == 'none':
                cmd.extend(['action', 'allow'])
            elif policy.action == 'discard':
                cmd.extend(['action', 'block'])
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            policy_id = policy_id or f"{policy.src}_{policy.dst}_{policy.direction}"
            self._policies[policy_id] = policy
            
            logger.info(f"Added XFRM policy: {policy_id}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to add XFRM policy: {e.stderr.decode()}")
            return False
    
    def delete_policy(
        self,
        src: str,
        dst: str,
        direction: str = 'out'
    ) -> bool:
        """
        Delete XFRM policy.
        
        Args:
            src: Source selector
            dst: Destination selector
            direction: Policy direction
        
        Returns:
            True if successful
        """
        try:
            subprocess.run(
                ['ip', 'xfrm', 'policy', 'del', 'src', src, 'dst', dst, 'dir', direction],
                check=True,
                capture_output=True
            )
            
            policy_id = f"{src}_{dst}_{direction}"
            if policy_id in self._policies:
                del self._policies[policy_id]
            
            logger.info(f"Deleted XFRM policy: {src} -> {dst} ({direction})")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to delete XFRM policy: {e.stderr.decode()}")
            return False
    
    def add_state(self, state: XFRMState, state_id: str = None) -> bool:
        """
        Add XFRM state (SA).
        
        Args:
            state: State definition
            state_id: Unique state identifier
        
        Returns:
            True if successful
        """
        try:
            cmd = [
                'ip', 'xfrm', 'state', 'add',
                'src', state.src,
                'dst', state.dst,
                'proto', state.proto,
                'spi', state.spi,
                'mode', state.mode
            ]
            
            # Encryption
            if state.enc_key:
                cmd.extend(['enc', state.encryption, f'0x{state.enc_key}'])
            
            # Authentication
            if state.auth_key:
                cmd.extend(['auth', state.auth, f'0x{state.auth_key}'])
            
            if state.reqid:
                cmd.extend(['reqid', str(state.reqid)])
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            state_id = state_id or f"{state.src}_{state.dst}_{state.spi}"
            self._states[state_id] = state
            
            logger.info(f"Added XFRM state: {state_id}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to add XFRM state: {e.stderr.decode()}")
            return False
    
    def delete_state(
        self,
        src: str,
        dst: str,
        proto: str = 'esp',
        spi: str = None
    ) -> bool:
        """
        Delete XFRM state (SA).
        
        Args:
            src: Source address
            dst: Destination address
            proto: Protocol
            spi: SPI value
        
        Returns:
            True if successful
        """
        try:
            cmd = ['ip', 'xfrm', 'state', 'del', 'src', src, 'dst', dst, 'proto', proto]
            
            if spi:
                cmd.extend(['spi', spi])
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            logger.info(f"Deleted XFRM state: {src} -> {dst}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to delete XFRM state: {e.stderr.decode()}")
            return False
    
    def flush_policies(self) -> bool:
        """Flush all XFRM policies."""
        try:
            subprocess.run(
                ['ip', 'xfrm', 'policy', 'flush'],
                check=True,
                capture_output=True
            )
            self._policies.clear()
            logger.info("Flushed all XFRM policies")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to flush policies: {e.stderr.decode()}")
            return False
    
    def flush_states(self) -> bool:
        """Flush all XFRM states."""
        try:
            subprocess.run(
                ['ip', 'xfrm', 'state', 'flush'],
                check=True,
                capture_output=True
            )
            self._states.clear()
            logger.info("Flushed all XFRM states")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to flush states: {e.stderr.decode()}")
            return False
    
    def list_policies(self) -> List[Dict]:
        """
        List current XFRM policies.
        
        Returns:
            List of policy dictionaries
        """
        try:
            result = subprocess.run(
                ['ip', '-j', 'xfrm', 'policy'],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                import json
                return json.loads(result.stdout) if result.stdout else []
        except Exception:
            pass
        
        # Fallback to parsing text output
        return self._parse_policy_output()
    
    def list_states(self) -> List[Dict]:
        """
        List current XFRM states.
        
        Returns:
            List of state dictionaries
        """
        try:
            result = subprocess.run(
                ['ip', '-j', 'xfrm', 'state'],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                import json
                return json.loads(result.stdout) if result.stdout else []
        except Exception:
            pass
        
        # Fallback to parsing text output
        return self._parse_state_output()
    
    def _parse_policy_output(self) -> List[Dict]:
        """Parse ip xfrm policy output."""
        try:
            result = subprocess.run(
                ['ip', 'xfrm', 'policy'],
                capture_output=True,
                text=True
            )
            
            policies = []
            current = {}
            
            for line in result.stdout.split('\n'):
                if line.startswith('src'):
                    if current:
                        policies.append(current)
                    current = {}
                    
                    # Parse src/dst
                    match = re.search(r'src\s+(\S+)\s+dst\s+(\S+)', line)
                    if match:
                        current['src'] = match.group(1)
                        current['dst'] = match.group(2)
                    
                    # Parse direction
                    match = re.search(r'dir\s+(\w+)', line)
                    if match:
                        current['dir'] = match.group(1)
                
                elif 'priority' in line:
                    match = re.search(r'priority\s+(\d+)', line)
                    if match:
                        current['priority'] = int(match.group(1))
            
            if current:
                policies.append(current)
            
            return policies
            
        except Exception as e:
            logger.error(f"Failed to parse policy output: {e}")
            return []
    
    def _parse_state_output(self) -> List[Dict]:
        """Parse ip xfrm state output."""
        try:
            result = subprocess.run(
                ['ip', 'xfrm', 'state'],
                capture_output=True,
                text=True
            )
            
            states = []
            current = {}
            
            for line in result.stdout.split('\n'):
                if line.startswith('src'):
                    if current:
                        states.append(current)
                    current = {}
                    
                    # Parse src/dst
                    match = re.search(r'src\s+(\S+)\s+dst\s+(\S+)', line)
                    if match:
                        current['src'] = match.group(1)
                        current['dst'] = match.group(2)
                
                elif 'proto' in line and 'spi' in line:
                    match = re.search(r'proto\s+(\w+)\s+spi\s+(\S+)', line)
                    if match:
                        current['proto'] = match.group(1)
                        current['spi'] = match.group(2)
            
            if current:
                states.append(current)
            
            return states
            
        except Exception as e:
            logger.error(f"Failed to parse state output: {e}")
            return []
    
    def get_statistics(self) -> Dict:
        """
        Get XFRM statistics.
        
        Returns:
            Statistics dictionary
        """
        stats = {
            'policies': 0,
            'states': 0,
            'interfaces': len(self._interfaces)
        }
        
        try:
            # Count policies
            result = subprocess.run(
                ['ip', 'xfrm', 'policy', 'count'],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                match = re.search(r'(\d+)\s+policies', result.stdout)
                if match:
                    stats['policies'] = int(match.group(1))
            
            # Count states
            result = subprocess.run(
                ['ip', 'xfrm', 'state', 'count'],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                match = re.search(r'(\d+)\s+states', result.stdout)
                if match:
                    stats['states'] = int(match.group(1))
            
        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
        
        return stats
    
    def add_route(
        self,
        destination: str,
        interface: str = None,
        gateway: str = None,
        table: int = None
    ) -> bool:
        """
        Add route for IPsec traffic.
        
        Args:
            destination: Destination network
            interface: Output interface
            gateway: Next hop gateway
            table: Routing table
        
        Returns:
            True if successful
        """
        try:
            cmd = ['ip', 'route', 'add', destination]
            
            if interface:
                cmd.extend(['dev', interface])
            
            if gateway:
                cmd.extend(['via', gateway])
            
            if table:
                cmd.extend(['table', str(table)])
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            logger.info(f"Added route: {destination}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to add route: {e.stderr.decode()}")
            return False
    
    def delete_route(
        self,
        destination: str,
        table: int = None
    ) -> bool:
        """
        Delete route.
        
        Args:
            destination: Destination network
            table: Routing table
        
        Returns:
            True if successful
        """
        try:
            cmd = ['ip', 'route', 'del', destination]
            
            if table:
                cmd.extend(['table', str(table)])
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            logger.info(f"Deleted route: {destination}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to delete route: {e.stderr.decode()}")
            return False
