"""
Unified IPsec CLI

Command-line interface for managing IPsec agents and tunnels.
"""

import os
import sys
import json
import argparse
from typing import Optional

import requests


class IPsecCLI:
    """
    IPsec Command Line Interface.
    
    Provides commands for managing IPsec agents, tunnels, and policies.
    """
    
    def __init__(self, server_url: str = None, api_key: str = None):
        """
        Initialize CLI.
        
        Args:
            server_url: Central management server URL
            api_key: API key for authentication
        """
        self.server_url = server_url or os.environ.get(
            'IPSEC_SERVER_URL',
            'http://localhost:5000'
        )
        self.api_key = api_key or os.environ.get('IPSEC_API_KEY', '')
        self.session = requests.Session()
        
        if self.api_key:
            self.session.headers['X-API-Key'] = self.api_key
        self.session.headers['Content-Type'] = 'application/json'
    
    def _api_url(self, endpoint: str) -> str:
        """Build API URL."""
        return f"{self.server_url.rstrip('/')}/api/v1/{endpoint.lstrip('/')}"
    
    def _request(self, method: str, endpoint: str, data: dict = None) -> dict:
        """Make API request."""
        try:
            response = self.session.request(
                method=method,
                url=self._api_url(endpoint),
                json=data,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
    
    # Device commands
    def list_devices(self, status: str = None):
        """List all registered devices."""
        params = f"?status={status}" if status else ""
        result = self._request('GET', f'devices{params}')
        
        devices = result.get('devices', [])
        if not devices:
            print("No devices found")
            return
        
        print(f"{'ID':<36} {'Hostname':<20} {'OS':<10} {'Status':<10} {'IP':<15}")
        print("-" * 95)
        
        for device in devices:
            print(
                f"{device['id']:<36} "
                f"{device.get('hostname', 'N/A'):<20} "
                f"{device.get('os_type', 'N/A'):<10} "
                f"{device.get('status', 'N/A'):<10} "
                f"{','.join(device.get('ip_addresses', [])[:1]):<15}"
            )
    
    def show_device(self, device_id: str):
        """Show device details."""
        result = self._request('GET', f'devices/{device_id}')
        print(json.dumps(result, indent=2))
    
    def remove_device(self, device_id: str):
        """Remove a device."""
        self._request('DELETE', f'devices/{device_id}')
        print(f"Device {device_id} removed")
    
    # Tunnel commands
    def list_tunnels(self, device_id: str = None):
        """List all tunnels."""
        params = f"?device_id={device_id}" if device_id else ""
        result = self._request('GET', f'tunnels{params}')
        
        tunnels = result.get('tunnels', [])
        if not tunnels:
            print("No tunnels found")
            return
        
        print(f"{'ID':<36} {'Name':<25} {'Status':<12} {'Peer':<15}")
        print("-" * 90)
        
        for tunnel in tunnels:
            print(
                f"{tunnel['id']:<36} "
                f"{tunnel.get('name', 'N/A'):<25} "
                f"{tunnel.get('status', 'N/A'):<12} "
                f"{tunnel.get('remote_endpoint', 'N/A'):<15}"
            )
    
    def show_tunnel(self, tunnel_id: str):
        """Show tunnel details."""
        result = self._request('GET', f'tunnels/{tunnel_id}')
        print(json.dumps(result, indent=2))
    
    def tunnel_stats(self, tunnel_id: str):
        """Show tunnel statistics."""
        result = self._request('GET', f'tunnels/{tunnel_id}')
        
        stats = result.get('stats', {})
        print(f"Tunnel: {result.get('name', tunnel_id)}")
        print(f"Status: {result.get('status', 'unknown')}")
        print(f"Uptime: {stats.get('uptime', 0)} seconds")
        print(f"Bytes In: {stats.get('bytes_in', 0)}")
        print(f"Bytes Out: {stats.get('bytes_out', 0)}")
        print(f"Packets In: {stats.get('packets_in', 0)}")
        print(f"Packets Out: {stats.get('packets_out', 0)}")
    
    def create_tunnel(
        self,
        name: str,
        peer: str,
        local_subnet: str,
        remote_subnet: str,
        auth: str = 'certificate'
    ):
        """Create a new tunnel."""
        data = {
            'name': name,
            'remote_endpoint': peer,
            'traffic_selectors': [{
                'local_subnets': [local_subnet],
                'remote_subnets': [remote_subnet]
            }],
            'auth_method': auth
        }
        
        result = self._request('POST', 'tunnels', data)
        print(f"Tunnel created: {result.get('id')}")
    
    def delete_tunnel(self, tunnel_id: str):
        """Delete a tunnel."""
        self._request('DELETE', f'tunnels/{tunnel_id}')
        print(f"Tunnel {tunnel_id} deleted")
    
    # Policy commands
    def list_policies(self):
        """List all policies."""
        result = self._request('GET', 'policies')
        
        policies = result.get('policies', [])
        if not policies:
            print("No policies found")
            return
        
        print(f"{'ID':<36} {'Name':<25} {'Enabled':<10} {'Devices':<10}")
        print("-" * 85)
        
        for policy in policies:
            print(
                f"{policy['id']:<36} "
                f"{policy.get('name', 'N/A'):<25} "
                f"{'Yes' if policy.get('enabled') else 'No':<10} "
                f"{len(policy.get('devices', [])):<10}"
            )
    
    def show_policy(self, policy_id: str):
        """Show policy details."""
        result = self._request('GET', f'policies/{policy_id}')
        print(json.dumps(result, indent=2))
    
    def apply_policy(self, policy_id: str, device_ids: list):
        """Apply policy to devices."""
        data = {'device_ids': device_ids}
        result = self._request('POST', f'policies/{policy_id}/apply', data)
        print(f"Policy applied to {len(device_ids)} devices")
    
    # Certificate commands
    def list_certificates(self, device_id: str = None):
        """List certificates."""
        params = f"?device_id={device_id}" if device_id else ""
        result = self._request('GET', f'certificates{params}')
        
        certs = result.get('certificates', [])
        if not certs:
            print("No certificates found")
            return
        
        print(f"{'ID':<36} {'Common Name':<30} {'Expires':<20} {'Valid':<8}")
        print("-" * 96)
        
        for cert in certs:
            print(
                f"{cert['id']:<36} "
                f"{cert.get('common_name', 'N/A'):<30} "
                f"{cert.get('not_after', 'N/A')[:19]:<20} "
                f"{'Yes' if cert.get('is_valid') else 'No':<8}"
            )
    
    def generate_certificate(self, common_name: str, device_id: str = None):
        """Generate a new certificate."""
        data = {'common_name': common_name}
        if device_id:
            data['device_id'] = device_id
        
        result = self._request('POST', 'certificates/generate', data)
        print(f"Certificate generated: {result.get('id')}")
        print(f"Fingerprint: {result.get('fingerprint')}")
    
    def revoke_certificate(self, cert_id: str, reason: str = None):
        """Revoke a certificate."""
        data = {'reason': reason} if reason else {}
        self._request('POST', f'certificates/{cert_id}/revoke', data)
        print(f"Certificate {cert_id} revoked")
    
    # Monitoring commands
    def status(self):
        """Show overall system status."""
        result = self._request('GET', 'monitoring/dashboard')
        
        print("=== System Status ===")
        print(f"Total Devices: {result.get('devices_total', 0)}")
        print(f"Online Devices: {result.get('devices_online', 0)}")
        print(f"Total Tunnels: {result.get('tunnels_total', 0)}")
        print(f"Active Tunnels: {result.get('tunnels_up', 0)}")
        print(f"Failed Tunnels: {result.get('tunnels_down', 0)}")
    
    def device_health(self, device_id: str):
        """Show device health."""
        result = self._request('GET', f'monitoring/device/{device_id}')
        
        print(f"=== Device Health: {device_id} ===")
        print(f"Status: {result.get('status', 'unknown')}")
        print(f"CPU Usage: {result.get('cpu_usage', 0)}%")
        print(f"Memory Usage: {result.get('memory_usage', 0)}%")
        print(f"Disk Usage: {result.get('disk_usage', 0)}%")
        print(f"Last Heartbeat: {result.get('last_heartbeat', 'N/A')}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Unified IPsec CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '-s', '--server',
        help='Server URL',
        default=None
    )
    parser.add_argument(
        '-k', '--api-key',
        help='API key',
        default=None
    )
    parser.add_argument(
        '-o', '--output',
        choices=['table', 'json'],
        default='table',
        help='Output format'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Device commands
    device_parser = subparsers.add_parser('device', help='Device management')
    device_sub = device_parser.add_subparsers(dest='action')
    
    device_list = device_sub.add_parser('list', help='List devices')
    device_list.add_argument('--status', help='Filter by status')
    
    device_show = device_sub.add_parser('show', help='Show device')
    device_show.add_argument('device_id', help='Device ID')
    
    device_remove = device_sub.add_parser('remove', help='Remove device')
    device_remove.add_argument('device_id', help='Device ID')
    
    # Tunnel commands
    tunnel_parser = subparsers.add_parser('tunnel', help='Tunnel management')
    tunnel_sub = tunnel_parser.add_subparsers(dest='action')
    
    tunnel_list = tunnel_sub.add_parser('list', help='List tunnels')
    tunnel_list.add_argument('--device', help='Filter by device')
    
    tunnel_show = tunnel_sub.add_parser('show', help='Show tunnel')
    tunnel_show.add_argument('tunnel_id', help='Tunnel ID')
    
    tunnel_stats = tunnel_sub.add_parser('stats', help='Tunnel statistics')
    tunnel_stats.add_argument('tunnel_id', help='Tunnel ID')
    
    tunnel_create = tunnel_sub.add_parser('create', help='Create tunnel')
    tunnel_create.add_argument('--name', required=True, help='Tunnel name')
    tunnel_create.add_argument('--peer', required=True, help='Peer address')
    tunnel_create.add_argument('--local-subnet', required=True, help='Local subnet')
    tunnel_create.add_argument('--remote-subnet', required=True, help='Remote subnet')
    tunnel_create.add_argument('--auth', default='certificate', help='Auth method')
    
    tunnel_delete = tunnel_sub.add_parser('delete', help='Delete tunnel')
    tunnel_delete.add_argument('tunnel_id', help='Tunnel ID')
    
    # Policy commands
    policy_parser = subparsers.add_parser('policy', help='Policy management')
    policy_sub = policy_parser.add_subparsers(dest='action')
    
    policy_sub.add_parser('list', help='List policies')
    
    policy_show = policy_sub.add_parser('show', help='Show policy')
    policy_show.add_argument('policy_id', help='Policy ID')
    
    policy_apply = policy_sub.add_parser('apply', help='Apply policy')
    policy_apply.add_argument('policy_id', help='Policy ID')
    policy_apply.add_argument('--devices', nargs='+', required=True, help='Device IDs')
    
    # Certificate commands
    cert_parser = subparsers.add_parser('cert', help='Certificate management')
    cert_sub = cert_parser.add_subparsers(dest='action')
    
    cert_list = cert_sub.add_parser('list', help='List certificates')
    cert_list.add_argument('--device', help='Filter by device')
    
    cert_gen = cert_sub.add_parser('generate', help='Generate certificate')
    cert_gen.add_argument('--cn', required=True, help='Common name')
    cert_gen.add_argument('--device', help='Device ID')
    
    cert_revoke = cert_sub.add_parser('revoke', help='Revoke certificate')
    cert_revoke.add_argument('cert_id', help='Certificate ID')
    cert_revoke.add_argument('--reason', help='Revocation reason')
    
    # Status command
    subparsers.add_parser('status', help='System status')
    
    # Health command
    health_parser = subparsers.add_parser('health', help='Device health')
    health_parser.add_argument('device_id', help='Device ID')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    cli = IPsecCLI(args.server, args.api_key)
    
    # Device commands
    if args.command == 'device':
        if args.action == 'list':
            cli.list_devices(args.status)
        elif args.action == 'show':
            cli.show_device(args.device_id)
        elif args.action == 'remove':
            cli.remove_device(args.device_id)
    
    # Tunnel commands
    elif args.command == 'tunnel':
        if args.action == 'list':
            cli.list_tunnels(args.device)
        elif args.action == 'show':
            cli.show_tunnel(args.tunnel_id)
        elif args.action == 'stats':
            cli.tunnel_stats(args.tunnel_id)
        elif args.action == 'create':
            cli.create_tunnel(
                args.name,
                args.peer,
                args.local_subnet,
                args.remote_subnet,
                args.auth
            )
        elif args.action == 'delete':
            cli.delete_tunnel(args.tunnel_id)
    
    # Policy commands
    elif args.command == 'policy':
        if args.action == 'list':
            cli.list_policies()
        elif args.action == 'show':
            cli.show_policy(args.policy_id)
        elif args.action == 'apply':
            cli.apply_policy(args.policy_id, args.devices)
    
    # Certificate commands
    elif args.command == 'cert':
        if args.action == 'list':
            cli.list_certificates(args.device)
        elif args.action == 'generate':
            cli.generate_certificate(args.cn, args.device)
        elif args.action == 'revoke':
            cli.revoke_certificate(args.cert_id, args.reason)
    
    # Status command
    elif args.command == 'status':
        cli.status()
    
    # Health command
    elif args.command == 'health':
        cli.device_health(args.device_id)


if __name__ == '__main__':
    main()
