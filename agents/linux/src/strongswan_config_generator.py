"""
StrongSwan Configuration Generator for All IPsec Modes

Generates swanctl.conf configurations for:
- ESP Tunnel Mode
- ESP Transport Mode
- AH Tunnel Mode
- AH Transport Mode
- ESP+AH Combined Tunnel Mode
- ESP+AH Combined Transport Mode
"""

import logging
from typing import Dict, List, Optional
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


class StrongSwanConfigGenerator:
    """Generate StrongSwan configurations for all IPsec modes."""
    
    @staticmethod
    def generate_connection_config(
        conn_name: str,
        local_ip: str,
        remote_ip: str,
        mode: IPsecMode = IPsecMode.ESP_TUNNEL,
        psk: str = None,
        encryption: str = 'aes256',
        integrity: str = 'sha256',
        dh_group: str = 'modp2048',
        ike_lifetime: str = '3h',
        sa_lifetime: str = '1h',
        local_subnet: str = None,
        remote_subnet: str = None
    ) -> Dict:
        """
        Generate StrongSwan connection configuration.
        
        Args:
            conn_name: Connection name
            local_ip: Local IP address
            remote_ip: Remote gateway IP
            mode: IPsec mode
            psk: Pre-shared key
            encryption: Encryption algorithm
            integrity: Integrity algorithm
            dh_group: DH group for IKE
            ike_lifetime: IKE SA lifetime
            sa_lifetime: IPsec SA lifetime
            local_subnet: Local subnet (for tunnel mode)
            remote_subnet: Remote subnet (for tunnel mode)
            
        Returns:
            Configuration dictionary
        """
        is_tunnel = 'tunnel' in mode.value
        is_transport = 'transport' in mode.value
        uses_esp = 'esp' in mode.value and 'ah' not in mode.value
        uses_ah = 'ah' in mode.value and 'esp' not in mode.value
        uses_both = 'esp-ah' in mode.value
        
        # Determine mode string for StrongSwan
        if is_tunnel:
            sw_mode = 'tunnel'
        else:
            sw_mode = 'transport'
        
        # Build ESP proposals
        esp_proposals = []
        if uses_esp:
            esp_proposals = [f'{encryption}-{integrity}-{dh_group}']
        elif uses_ah:
            # AH doesn't use encryption, only integrity
            esp_proposals = [f'{integrity}-{dh_group}']
        elif uses_both:
            # Combined ESP+AH
            esp_proposals = [f'{encryption}-{integrity}-{dh_group}']
        
        # Build child SA configuration
        child_config = {
            'mode': sw_mode,
            'rekey_time': sa_lifetime,
            'dpd_action': 'restart'
        }
        
        # Set traffic selectors
        if is_tunnel:
            child_config['local_ts'] = [local_subnet or f'{local_ip}/32']
            child_config['remote_ts'] = [remote_subnet or f'{remote_ip}/32']
        else:
            # Transport mode uses dynamic traffic selectors
            child_config['local_ts'] = ['dynamic']
            child_config['remote_ts'] = ['dynamic']
        
        # Set proposals based on mode
        if uses_esp:
            child_config['esp_proposals'] = esp_proposals
        elif uses_ah:
            child_config['ah_proposals'] = esp_proposals
        elif uses_both:
            child_config['esp_proposals'] = esp_proposals
            # Note: StrongSwan combines ESP+AH in proposals
            child_config['esp_proposals'] = [f'{encryption}-{integrity}+{integrity}-{dh_group}']
        
        # Build IKE configuration
        ike_config = {
            'local_addrs': [local_ip],
            'remote_addrs': [remote_ip],
            'version': '2',
            'proposals': [f'{encryption}-{integrity}-{dh_group}'],
            'rekey_time': ike_lifetime,
            'keyingtries': '0',  # Infinite retries
            'local': {
                'auth': 'psk' if psk else 'pubkey',
                'id': local_ip
            },
            'remote': {
                'auth': 'psk' if psk else 'pubkey',
                'id': remote_ip
            },
            'children': {
                f'{conn_name}-child': child_config
            }
        }
        
        return {conn_name: ike_config}
    
    @staticmethod
    def generate_secrets_config(
        local_id: str,
        remote_id: str,
        psk: str
    ) -> Dict:
        """
        Generate secrets configuration for PSK.
        
        Args:
            local_id: Local identifier
            remote_id: Remote identifier
            psk: Pre-shared key
            
        Returns:
            Secrets dictionary
        """
        return {
            'secrets': {
                f'ike-{local_id}-{remote_id}': {
                    'id': [local_id, remote_id],
                    'secret': psk
                }
            }
        }
    
    @staticmethod
    def write_swanctl_conf(
        config_dict: Dict,
        output_path: str = '/etc/swanctl/swanctl.conf'
    ) -> bool:
        """
        Write swanctl.conf file.
        
        Args:
            config_dict: Configuration dictionary
            output_path: Output file path
            
        Returns:
            True if successful
        """
        try:
            import yaml
            
            with open(output_path, 'w') as f:
                # StrongSwan uses a specific format
                f.write("# Generated by Unified IPsec Solution\n")
                f.write("# StrongSwan swanctl configuration\n\n")
                
                # Write connections
                if 'connections' in config_dict:
                    f.write("connections {\n")
                    for conn_name, conn_config in config_dict['connections'].items():
                        StrongSwanConfigGenerator._write_connection(f, conn_name, conn_config, indent=1)
                    f.write("}\n\n")
                
                # Write secrets
                if 'secrets' in config_dict:
                    f.write("secrets {\n")
                    for secret_name, secret_config in config_dict['secrets'].items():
                        StrongSwanConfigGenerator._write_secret(f, secret_name, secret_config, indent=1)
                    f.write("}\n")
            
            logger.info(f"Configuration written to {output_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to write configuration: {e}")
            return False
    
    @staticmethod
    def _write_connection(f, name: str, config: Dict, indent: int = 0):
        """Write a connection block."""
        ind = '  ' * indent
        f.write(f"{ind}{name} {{\n")
        
        for key, value in config.items():
            if key == 'children':
                # Recursively write children
                f.write(f"{ind}  children {{\n")
                for child_name, child_config in value.items():
                    StrongSwanConfigGenerator._write_dict(f, child_name, child_config, indent + 2)
                f.write(f"{ind}  }}\n")
            elif key in ['local', 'remote']:
                f.write(f"{ind}  {key} {{\n")
                for k, v in value.items():
                    if isinstance(v, list):
                        f.write(f"{ind}    {k} = {','.join(v)}\n")
                    else:
                        f.write(f"{ind}    {k} = {v}\n")
                f.write(f"{ind}  }}\n")
            elif isinstance(value, list):
                f.write(f"{ind}  {key} = {','.join(value)}\n")
            else:
                f.write(f"{ind}  {key} = {value}\n")
        
        f.write(f"{ind}}}\n")
    
    @staticmethod
    def _write_dict(f, name: str, config: Dict, indent: int = 0):
        """Write a nested dictionary block."""
        ind = '  ' * indent
        f.write(f"{ind}{name} {{\n")
        
        for key, value in config.items():
            if isinstance(value, list):
                f.write(f"{ind}  {key} = {','.join(str(v) for v in value)}\n")
            elif isinstance(value, dict):
                f.write(f"{ind}  {key} {{\n")
                for k, v in value.items():
                    f.write(f"{ind}    {k} = {v}\n")
                f.write(f"{ind}  }}\n")
            else:
                f.write(f"{ind}  {key} = {value}\n")
        
        f.write(f"{ind}}}\n")
    
    @staticmethod
    def _write_secret(f, name: str, config: Dict, indent: int = 0):
        """Write a secret block."""
        ind = '  ' * indent
        f.write(f"{ind}{name} {{\n")
        
        if 'id' in config:
            ids = ','.join(config['id'])
            f.write(f"{ind}  id = {ids}\n")
        if 'secret' in config:
            f.write(f"{ind}  secret = {config['secret']}\n")
        
        f.write(f"{ind}}}\n")


def main():
    """Example usage."""
    generator = StrongSwanConfigGenerator()
    
    # Generate configurations for all modes
    modes = [
        (IPsecMode.ESP_TUNNEL, "esp_tunnel"),
        (IPsecMode.ESP_TRANSPORT, "esp_transport"),
        (IPsecMode.AH_TUNNEL, "ah_tunnel"),
        (IPsecMode.AH_TRANSPORT, "ah_transport"),
        (IPsecMode.ESP_AH_TUNNEL, "esp_ah_tunnel"),
        (IPsecMode.ESP_AH_TRANSPORT, "esp_ah_transport"),
    ]
    
    local_ip = "10.221.108.85"
    remote_ip = "10.221.108.81"
    psk = "unified-ipsec-psk-2025-secure"
    
    all_configs = {'connections': {}, 'secrets': {}}
    
    for mode, conn_name in modes:
        config = generator.generate_connection_config(
            conn_name=conn_name,
            local_ip=local_ip,
            remote_ip=remote_ip,
            mode=mode,
            psk=psk,
            local_subnet=f"{local_ip}/32",
            remote_subnet=f"{remote_ip}/32"
        )
        all_configs['connections'].update(config)
        
        # Add secret
        secret = generator.generate_secrets_config(local_ip, remote_ip, psk)
        all_configs['secrets'].update(secret['secrets'])
    
    # Write configuration
    print("Generated configuration for all IPsec modes:")
    print(f"Connections: {len(all_configs['connections'])}")
    print(f"Secrets: {len(all_configs['secrets'])}")
    
    # In production, write to /etc/swanctl/swanctl.conf
    # generator.write_swanctl_conf(all_configs)


if __name__ == "__main__":
    main()
