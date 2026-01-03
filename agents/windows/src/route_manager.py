"""
Route Manager for Virtual Adapters

Manages routing tables and IP configuration for virtual network adapters.
"""

import os
import logging
import subprocess
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)


class RouteManager:
    """
    Manages routes and IP configuration for virtual adapters.
    
    Uses Windows netsh and route commands to configure networking.
    """
    
    def __init__(self):
        """Initialize route manager."""
        self._routes: List[Tuple[str, str, str]] = []  # (destination, mask, gateway)
    
    def get_adapter_index(self, adapter_name: str) -> Optional[int]:
        """
        Get adapter index by name.
        
        Args:
            adapter_name: Name of the adapter
        
        Returns:
            Adapter interface index
        """
        try:
            result = subprocess.run(
                ['netsh', 'interface', 'show', 'interface'],
                capture_output=True,
                text=True,
                check=True
            )
            
            for line in result.stdout.split('\n'):
                if adapter_name in line:
                    parts = line.split()
                    if len(parts) >= 3:
                        # Interface index is typically the last numeric column
                        for part in parts:
                            if part.isdigit():
                                return int(part)
            
            logger.warning(f"Adapter not found: {adapter_name}")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get adapter index: {e}")
            return None
    
    def set_adapter_ip(
        self,
        adapter_name: str,
        ip_address: str,
        netmask: str = "255.255.255.252"
    ) -> bool:
        """
        Set IP address on adapter.
        
        Args:
            adapter_name: Name of the adapter
            ip_address: IP address to assign
            netmask: Subnet mask
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Setting IP {ip_address}/{netmask} on {adapter_name}")
            
            # Use netsh to set IP address
            result = subprocess.run(
                [
                    'netsh', 'interface', 'ip', 'set', 'address',
                    f'name={adapter_name}',
                    'source=static',
                    f'addr={ip_address}',
                    f'mask={netmask}'
                ],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                logger.error(f"Failed to set IP: {result.stderr}")
                return False
            
            logger.info(f"IP address set successfully on {adapter_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to set adapter IP: {e}")
            return False
    
    def add_route(
        self,
        destination: str,
        netmask: str,
        gateway: str,
        metric: int = 10,
        if_index: int = None
    ) -> bool:
        """
        Add a route to the routing table.
        
        Args:
            destination: Destination network
            netmask: Network mask
            gateway: Gateway IP
            metric: Route metric
            if_index: Interface index (optional)
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Adding route {destination}/{netmask} via {gateway}")
            
            cmd = ['route', 'add', destination, 'mask', netmask, gateway, 'metric', str(metric)]
            
            if if_index:
                cmd.extend(['if', str(if_index)])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            # Route command returns 0 on success, but also if route exists
            if result.returncode != 0 and 'already exists' not in result.stdout.lower():
                logger.error(f"Failed to add route: {result.stderr or result.stdout}")
                return False
            
            # Track route for cleanup
            self._routes.append((destination, netmask, gateway))
            
            logger.info(f"Route added successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add route: {e}")
            return False
    
    def delete_route(self, destination: str, netmask: str = None) -> bool:
        """
        Delete a route from the routing table.
        
        Args:
            destination: Destination network
            netmask: Network mask (optional)
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Deleting route {destination}")
            
            cmd = ['route', 'delete', destination]
            if netmask:
                cmd.extend(['mask', netmask])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0 and 'not found' not in result.stdout.lower():
                logger.error(f"Failed to delete route: {result.stderr or result.stdout}")
                return False
            
            # Remove from tracked routes
            self._routes = [
                (dst, mask, gw) for dst, mask, gw in self._routes
                if dst != destination or (netmask and mask != netmask)
            ]
            
            logger.info(f"Route deleted successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete route: {e}")
            return False
    
    def add_route_cidr(
        self,
        cidr: str,
        gateway: str,
        metric: int = 10,
        if_index: int = None
    ) -> bool:
        """
        Add route using CIDR notation.
        
        Args:
            cidr: Destination in CIDR notation (e.g., "192.168.1.0/24")
            gateway: Gateway IP
            metric: Route metric
            if_index: Interface index (optional)
        
        Returns:
            True if successful
        """
        try:
            if '/' not in cidr:
                logger.error(f"Invalid CIDR notation: {cidr}")
                return False
            
            network, prefix = cidr.split('/')
            prefix_len = int(prefix)
            
            # Convert prefix length to netmask
            netmask = self._prefix_to_netmask(prefix_len)
            
            return self.add_route(network, netmask, gateway, metric, if_index)
            
        except Exception as e:
            logger.error(f"Failed to add route from CIDR: {e}")
            return False
    
    def _prefix_to_netmask(self, prefix_len: int) -> str:
        """
        Convert prefix length to netmask.
        
        Args:
            prefix_len: Prefix length (0-32)
        
        Returns:
            Netmask in dotted decimal notation
        """
        mask = (0xFFFFFFFF << (32 - prefix_len)) & 0xFFFFFFFF
        return '.'.join([
            str((mask >> 24) & 0xFF),
            str((mask >> 16) & 0xFF),
            str((mask >> 8) & 0xFF),
            str(mask & 0xFF)
        ])
    
    def flush_routes_for_gateway(self, gateway: str) -> bool:
        """
        Remove all routes for a specific gateway.
        
        Args:
            gateway: Gateway IP address
        
        Returns:
            True if successful
        """
        success = True
        routes_to_remove = [
            (dst, mask, gw) for dst, mask, gw in self._routes
            if gw == gateway
        ]
        
        for destination, netmask, _ in routes_to_remove:
            if not self.delete_route(destination, netmask):
                success = False
        
        return success
    
    def get_routes(self) -> List[Tuple[str, str, str]]:
        """
        Get all managed routes.
        
        Returns:
            List of (destination, netmask, gateway) tuples
        """
        return self._routes.copy()
    
    def cleanup(self) -> bool:
        """
        Remove all managed routes.
        
        Returns:
            True if all routes removed successfully
        """
        logger.info("Cleaning up routes")
        success = True
        
        routes_copy = self._routes.copy()
        for destination, netmask, _ in routes_copy:
            if not self.delete_route(destination, netmask):
                success = False
        
        return success
    
    def set_adapter_up(self, adapter_name: str) -> bool:
        """
        Enable an adapter.
        
        Args:
            adapter_name: Name of the adapter
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Enabling adapter: {adapter_name}")
            
            result = subprocess.run(
                ['netsh', 'interface', 'set', 'interface', adapter_name, 'admin=enabled'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                logger.error(f"Failed to enable adapter: {result.stderr}")
                return False
            
            logger.info(f"Adapter enabled: {adapter_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to enable adapter: {e}")
            return False
    
    def set_adapter_down(self, adapter_name: str) -> bool:
        """
        Disable an adapter.
        
        Args:
            adapter_name: Name of the adapter
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Disabling adapter: {adapter_name}")
            
            result = subprocess.run(
                ['netsh', 'interface', 'set', 'interface', adapter_name, 'admin=disabled'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                logger.error(f"Failed to disable adapter: {result.stderr}")
                return False
            
            logger.info(f"Adapter disabled: {adapter_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to disable adapter: {e}")
            return False
